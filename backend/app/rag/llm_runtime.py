"""LLM wrappers for batch runs (smoke, eval). The /ask API uses neither.

- PacedLLM: client-side pacing under a tokens-per-minute and requests-per-minute
  budget, using a 60 s sliding window of the tokens actually used.
- CachingLLM: on-disk cache of answers keyed by provider + generation parameters +
  system prompt + messages (which carry the context) + schema + max_tokens. Only
  answers that pass `validator` (or safety refusals) are stored, so a schema retry
  never gets the same bad answer back.

Order: CachingLLM(PacedLLM(provider)) - cache hits are not paced.
"""

from __future__ import annotations

import dataclasses
import hashlib
import json
import logging
import time
from collections import deque
from collections.abc import Callable
from pathlib import Path
from typing import Any

from app.providers import ChatMessage, LLMProvider, LLMResponse

log = logging.getLogger(__name__)

WINDOW_SECONDS = 60.0


def _params(llm: Any) -> dict[str, Any]:
    fn = getattr(llm, "params", None)
    return fn() if callable(fn) else {}


class PacedLLM:
    def __init__(
        self,
        inner: LLMProvider,
        *,
        tokens_per_minute: int = 0,
        requests_per_minute: int = 0,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self.inner = inner
        self.tpm = tokens_per_minute
        self.rpm = requests_per_minute
        self._clock = clock
        self._sleep = sleep
        self._window: deque[tuple[float, int]] = deque()  # (finished_at, tokens)
        self._last_output = 0
        self.waited_seconds = 0.0

    def params(self) -> dict[str, Any]:
        return _params(self.inner)

    def _estimate(self, system: str, messages: list[ChatMessage]) -> int:
        chars = len(system) + sum(len(m.content) for m in messages)
        # ~3 characters per token for Vietnamese text; output = last call's output.
        return chars // 3 + (self._last_output or 1000)

    def _wait_for_budget(self, estimate: int) -> float:
        """Sleeps until the budget allows the call; returns the seconds slept."""
        waited = 0.0
        while True:
            now = self._clock()
            while self._window and now - self._window[0][0] >= WINDOW_SECONDS:
                self._window.popleft()
            used = sum(t for _, t in self._window)
            tokens_ok = not self.tpm or used + estimate <= self.tpm or not self._window
            requests_ok = not self.rpm or len(self._window) < self.rpm
            if tokens_ok and requests_ok:
                return waited
            wait = WINDOW_SECONDS - (now - self._window[0][0]) + 0.5
            log.info("pacing: %d tokens used in window, waiting %.1fs", used, wait)
            self.waited_seconds += wait
            waited += wait
            self._sleep(wait)

    def generate(self, system, messages, *, json_schema=None, max_tokens=1024) -> LLMResponse:
        wait_ms = round(self._wait_for_budget(self._estimate(system, messages)) * 1000, 1)
        try:
            resp = self.inner.generate(
                system, messages, json_schema=json_schema, max_tokens=max_tokens
            )
        except Exception as e:
            self._window.append((self._clock(), self._estimate(system, messages)))
            e.pacing_wait_ms = wait_ms  # type: ignore[attr-defined]
            raise
        self._last_output = resp.output_tokens
        self._window.append((self._clock(), resp.input_tokens + resp.output_tokens))
        return dataclasses.replace(resp, pacing_wait_ms=resp.pacing_wait_ms + wait_ms)


class CachingLLM:
    def __init__(
        self,
        inner: LLMProvider,
        cache_dir: Path,
        *,
        validator: Callable[[str], bool] | None = None,
    ) -> None:
        self.inner = inner
        self.cache_dir = Path(cache_dir)
        self.validator = validator
        self.hits = 0
        self.misses = 0

    def params(self) -> dict[str, Any]:
        return _params(self.inner)

    def key(self, system, messages, json_schema, max_tokens) -> str:
        inner = self.inner
        while hasattr(inner, "inner"):  # unwrap pacing to name the real provider
            inner = inner.inner
        material = {
            "provider": type(inner).__name__,
            "params": _params(inner),
            "system": system,
            "messages": [[m.role, m.content] for m in messages],
            "json_schema": json_schema,
            "max_tokens": max_tokens,
        }
        blob = json.dumps(material, ensure_ascii=False, sort_keys=True)
        return hashlib.sha256(blob.encode("utf-8")).hexdigest()

    def generate(self, system, messages, *, json_schema=None, max_tokens=1024) -> LLMResponse:
        key = self.key(system, messages, json_schema, max_tokens)
        path = self.cache_dir / f"{key}.json"
        if path.exists():
            self.hits += 1
            data = json.loads(path.read_text(encoding="utf-8"))["response"]
            return LLMResponse(**{**data, "cached": True, "pacing_wait_ms": 0.0})
        self.misses += 1
        resp = self.inner.generate(system, messages, json_schema=json_schema, max_tokens=max_tokens)
        keep = resp.stop_reason == "refusal" or self.validator is None or self.validator(resp.text)
        if keep:
            self.cache_dir.mkdir(parents=True, exist_ok=True)
            stored = {**dataclasses.asdict(resp), "pacing_wait_ms": 0.0}
            record = {"created_at": time.time(), "response": stored}
            path.write_text(json.dumps(record, ensure_ascii=False, indent=1), encoding="utf-8")
        return resp
