"""How /ask runs a question: answer cache, bounded worker threads, time limit (ADR 0019)."""

from __future__ import annotations

import asyncio
import contextvars
import datetime as dt
import hashlib
import json
import re
import threading
import time
import unicodedata
from collections import OrderedDict
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor

from app import metrics
from app.api.errors import ApiError
from app.api.limits import RateLimiter
from app.config import Settings
from app.rag.guard import deadline
from app.rag.output_filter import VERSION as OUTPUT_FILTER_VERSION
from app.rag.pipeline import AskPipeline
from app.rag.prompt import ANSWER_SCHEMA, build_user_message
from app.rag.schemas import AskResponse
from app.rag.versioning import REFUSE_RANK

# Prompt tags a question must not be able to open or close.
_TAG_RE = re.compile(
    r"<(?=\s*/?\s*(?:ngu_canh|cau_hoi|dieu|khoan|noi_dung|cau_dan)\b)", re.IGNORECASE
)


def neutralize_tags(question: str) -> str:
    """Keeps a question inside <cau_hoi>: the "<" of our own prompt tags becomes U+2039.
    Any other question, including every eval question, is returned unchanged."""
    return _TAG_RE.sub("\u2039", question)


def normalize_question(question: str) -> str:
    """Cache key form: NFC, lower case, single spaces, no closing punctuation."""
    q = unicodedata.normalize("NFC", question).casefold()
    return " ".join(q.split()).rstrip(" ?.!…")


def config_version(p: AskPipeline) -> str:
    """Short hash of everything that decides an answer; a change empties the cache."""
    params = getattr(p.llm, "params", None)
    material = {
        "llm": params() if callable(params) else type(p.llm).__name__,
        "max_tokens": p.max_tokens,
        "system_prompt": p.system_prompt,
        "user_message": build_user_message("", "", dt.date(2000, 1, 1)),
        "schema": ANSWER_SCHEMA,
        "verify": p.verifier is not None,
        "top_k": p.top_k,
        "embedding": p.embedder.identity.key,
        "refuse_rank": REFUSE_RANK,
        "output_filter": OUTPUT_FILTER_VERSION,
        "law": p.meta.sha256,
        "coverage": [p.meta.coverage_until.isoformat(), *p.meta.not_included],
    }
    blob = json.dumps(material, ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(blob.encode()).hexdigest()[:12]


class AnswerCache:
    """In-memory LRU with a TTL. Keys are hashes and the question is blanked in the
    stored response, so no question text is kept."""

    def __init__(
        self, ttl_seconds: float, max_entries: int, clock: Callable[[], float] = time.time
    ) -> None:
        self.ttl = ttl_seconds
        self.max_entries = max_entries
        self._clock = clock
        self._data: OrderedDict[str, tuple[float, AskResponse]] = OrderedDict()
        self._lock = threading.Lock()

    @staticmethod
    def key(question: str, as_of: dt.date, version: str) -> str:
        blob = json.dumps([normalize_question(question), as_of.isoformat(), version])
        return hashlib.sha256(blob.encode()).hexdigest()

    def get(self, key: str) -> AskResponse | None:
        with self._lock:
            entry = self._data.get(key)
            if entry is None:
                return None
            stored_at, resp = entry
            if self._clock() - stored_at >= self.ttl:
                del self._data[key]
                return None
            self._data.move_to_end(key)
        at = dt.datetime.fromtimestamp(stored_at, dt.UTC)
        return resp.model_copy(update={"from_cache": True, "cached_at": at})

    def put(self, key: str, resp: AskResponse) -> None:
        # A refusal of the model's safety layer may be a one-off: ask again next time.
        if self.ttl <= 0 or resp.refusal_reason == "llm_refusal":
            return
        with self._lock:
            self._data[key] = (self._clock(), resp.model_copy(update={"question": ""}))
            self._data.move_to_end(key)
            while len(self._data) > self.max_entries:
                self._data.popitem(last=False)


class Runtime:
    """Limits shared by the requests of one API process."""

    def __init__(self, s: Settings) -> None:
        self.trusted_proxies = s.trusted_proxy_count
        self.ask_limiter = RateLimiter([(s.ask_rate_per_minute, 60), (s.ask_rate_per_day, 86400)])
        self.read_limiter = RateLimiter([(s.read_rate_per_minute, 60)])
        self.feedback_limiter = RateLimiter([(s.feedback_rate_per_minute, 60)])
        self.cache = AnswerCache(s.answer_cache_ttl_seconds, s.answer_cache_max_entries)
        self.timeout = s.ask_timeout_seconds
        self.queue_timeout = s.ask_queue_timeout_seconds
        self._pool = ThreadPoolExecutor(s.ask_max_concurrency, thread_name_prefix="ask")
        self._slots = asyncio.Semaphore(s.ask_max_concurrency)
        metrics.WORKERS.set(s.ask_max_concurrency)

    async def run[T](self, fn: Callable[[], T]) -> T:
        """Runs blocking `fn` in a worker thread. SERVER_BUSY if no worker frees up in
        time, TIMEOUT if it takes too long. A thread cannot be stopped, so its slot stays
        taken until it ends; the deadline keeps it from starting another LLM call."""
        waiting = time.perf_counter()
        try:
            await asyncio.wait_for(self._slots.acquire(), self.queue_timeout)
        except TimeoutError:
            raise ApiError("SERVER_BUSY", retry_after=10) from None
        finally:
            metrics.STEP_SECONDS.labels("queue").observe(time.perf_counter() - waiting)
        metrics.RUNNING.inc()
        ctx = contextvars.copy_context()
        ctx.run(deadline.set, time.monotonic() + self.timeout)
        future = asyncio.get_running_loop().run_in_executor(self._pool, ctx.run, fn)

        def finished(f: asyncio.Future) -> None:
            self._slots.release()
            metrics.RUNNING.dec()
            if not f.cancelled():
                f.exception()  # mark as seen: after a timeout nobody awaits it

        future.add_done_callback(finished)
        try:
            return await asyncio.wait_for(asyncio.shield(future), self.timeout)
        except TimeoutError:
            raise ApiError("TIMEOUT") from None
