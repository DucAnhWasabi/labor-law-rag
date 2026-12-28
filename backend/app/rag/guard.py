"""What /ask puts around the frozen providers: a token budget, a deadline, one embedding
at a time. None of it changes a prompt, a parameter or a result: `GuardedLLM` passes its
arguments on untouched and `SerialEmbedding` returns the inner vectors (ADR 0019).

Budget: tokens and requests over the last 24 hours, kept in hourly buckets. The provider
counts a rolling day, so a budget reset at midnight could let two days' worth through.
A call reserves an estimate first and is settled with the reported usage afterwards.
"""

from __future__ import annotations

import datetime as dt
import threading
import time
from collections.abc import Callable
from contextvars import ContextVar
from dataclasses import dataclass
from typing import Any, Protocol

from sqlalchemy import BigInteger, DateTime, Engine, Integer, func, select, text
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Mapped, Session, mapped_column

from app import metrics
from app.db import Base
from app.providers import (
    ChatMessage,
    EmbeddingProvider,
    LLMError,
    LLMProvider,
    LLMQuotaExceededError,
    LLMRateLimitError,
    LLMResponse,
)

WINDOW_HOURS = 24
# Reserved for the output of one call. Longest answer of the dev run: 848 tokens.
OUTPUT_RESERVE = 1000

# time.monotonic() value after which no new LLM call may start (set per /ask request).
deadline: ContextVar[float | None] = ContextVar("ask_deadline", default=None)


class LLMBudgetExceededError(LLMError):
    """Our own daily budget is used up; the provider was not called."""

    def __init__(self, retry_after: int) -> None:
        super().__init__("daily LLM budget exhausted")
        self.retry_after = retry_after


class LLMDeadlineError(LLMError):
    """The request ran out of time before this call could start."""


@dataclass(frozen=True)
class Bucket:
    hour: dt.datetime
    tokens: int
    requests: int


class UsageLedger(Protocol):
    def reserve(self, tokens: int, check: Callable[[list[Bucket]], None]) -> dt.datetime:
        """Atomically: `check` the buckets of the window (it raises to refuse), then add
        `tokens` and one request to the current bucket. Returns that bucket's hour."""
        ...

    def buckets(self) -> list[Bucket]: ...

    def adjust(self, hour: dt.datetime, tokens: int, requests: int) -> None:
        """Adds (possibly negative) amounts to the bucket of `hour`."""
        ...


def utcnow() -> dt.datetime:
    return dt.datetime.now(dt.UTC)


def _hour(t: dt.datetime) -> dt.datetime:
    return t.replace(minute=0, second=0, microsecond=0)


class InMemoryLedger:
    """For tests and offline runs; forgotten on restart."""

    def __init__(self, now: Callable[[], dt.datetime] = utcnow) -> None:
        self._now = now
        self._data: dict[dt.datetime, list[int]] = {}
        self._lock = threading.RLock()

    def buckets(self) -> list[Bucket]:
        start = _hour(self._now()) - dt.timedelta(hours=WINDOW_HOURS)
        with self._lock:
            return [Bucket(h, t, r) for h, (t, r) in sorted(self._data.items()) if h >= start]

    def reserve(self, tokens: int, check: Callable[[list[Bucket]], None]) -> dt.datetime:
        with self._lock:
            check(self.buckets())
            hour = _hour(self._now())
            self.adjust(hour, tokens, 1)
            return hour

    def adjust(self, hour: dt.datetime, tokens: int, requests: int) -> None:
        with self._lock:
            b = self._data.setdefault(hour, [0, 0])
            b[0] = max(0, b[0] + tokens)
            b[1] = max(0, b[1] + requests)


class LLMUsageRow(Base):
    __tablename__ = "llm_usage_hourly"

    hour: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), primary_key=True)
    tokens: Mapped[int] = mapped_column(BigInteger)
    requests: Mapped[int] = mapped_column(Integer)


class PgLedger:
    """Shared by every API process and kept across restarts (Alembic 0004)."""

    _LOCK_KEY = 5_202_026  # arbitrary; serialises check-and-reserve between processes

    def __init__(self, engine: Engine, now: Callable[[], dt.datetime] = utcnow) -> None:
        self.engine = engine
        self._now = now

    def _buckets(self, s: Session) -> list[Bucket]:
        start = _hour(self._now()) - dt.timedelta(hours=WINDOW_HOURS)
        rows = s.scalars(
            select(LLMUsageRow).where(LLMUsageRow.hour >= start).order_by(LLMUsageRow.hour)
        )
        return [Bucket(r.hour, r.tokens, r.requests) for r in rows]

    def _add(self, s: Session, hour: dt.datetime, tokens: int, requests: int) -> None:
        stmt = insert(LLMUsageRow).values(
            hour=hour, tokens=max(0, tokens), requests=max(0, requests)
        )
        s.execute(
            stmt.on_conflict_do_update(
                index_elements=[LLMUsageRow.hour],
                set_={
                    "tokens": func.greatest(0, LLMUsageRow.tokens + tokens),
                    "requests": func.greatest(0, LLMUsageRow.requests + requests),
                },
            )
        )

    def buckets(self) -> list[Bucket]:
        with Session(self.engine) as s:
            return self._buckets(s)

    def reserve(self, tokens: int, check: Callable[[list[Bucket]], None]) -> dt.datetime:
        with Session(self.engine) as s, s.begin():
            s.execute(text("SELECT pg_advisory_xact_lock(:k)"), {"k": self._LOCK_KEY})
            check(self._buckets(s))
            hour = _hour(self._now())
            self._add(s, hour, tokens, 1)
            return hour

    def adjust(self, hour: dt.datetime, tokens: int, requests: int) -> None:
        with Session(self.engine) as s, s.begin():
            self._add(s, hour, tokens, requests)


class Budget:
    """At most `max_tokens` and `max_requests` in the last 24 hours."""

    def __init__(
        self,
        ledger: UsageLedger,
        *,
        max_tokens: int,
        max_requests: int,
        now: Callable[[], dt.datetime] = utcnow,
    ) -> None:
        self.ledger = ledger
        self.max_tokens = max_tokens
        self.max_requests = max_requests
        self._now = now

    def _checker(self, tokens: int) -> Callable[[list[Bucket]], None]:
        def check(buckets: list[Bucket]) -> None:
            used_t = sum(b.tokens for b in buckets) + tokens
            used_r = sum(b.requests for b in buckets) + 1
            if used_t <= self.max_tokens and used_r <= self.max_requests:
                return
            # Free again when enough of the oldest buckets have left the window.
            until = self._now() + dt.timedelta(hours=1)
            for b in buckets:
                used_t -= b.tokens
                used_r -= b.requests
                until = b.hour + dt.timedelta(hours=WINDOW_HOURS + 1)
                if used_t <= self.max_tokens and used_r <= self.max_requests:
                    break
            raise LLMBudgetExceededError(max(60, int((until - self._now()).total_seconds())))

        return check

    def check(self, tokens: int = 0) -> None:
        """Raises LLMBudgetExceededError if one more call of `tokens` does not fit."""
        self._checker(tokens)(self.ledger.buckets())

    def reserve(self, tokens: int) -> dt.datetime:
        return self.ledger.reserve(tokens, self._checker(tokens))

    def remaining(self) -> tuple[int, int]:
        """(tokens, requests) left in the window."""
        buckets = self.ledger.buckets()
        return (
            max(0, self.max_tokens - sum(b.tokens for b in buckets)),
            max(0, self.max_requests - sum(b.requests for b in buckets)),
        )


class GuardedLLM:
    """Budget and deadline around the answer LLM. Arguments are passed on unchanged."""

    def __init__(self, inner: LLMProvider, budget: Budget) -> None:
        self.inner = inner
        self.budget = budget

    def params(self) -> dict[str, Any]:
        fn = getattr(self.inner, "params", None)
        return fn() if callable(fn) else {}

    @staticmethod
    def estimate(system: str, messages: list[ChatMessage]) -> int:
        # ~3 characters per token for Vietnamese text (as in llm_runtime.PacedLLM).
        return (len(system) + sum(len(m.content) for m in messages)) // 3 + OUTPUT_RESERVE

    def generate(self, system, messages, *, json_schema=None, max_tokens=1024) -> LLMResponse:
        limit = deadline.get()
        if limit is not None and time.monotonic() >= limit:
            raise LLMDeadlineError("deadline passed before the LLM call")
        reserved = self.estimate(system, messages)
        try:
            hour = self.budget.reserve(reserved)
        except LLMBudgetExceededError:
            metrics.LLM_CALLS.labels("budget").inc()
            raise
        try:
            resp = self.inner.generate(
                system, messages, json_schema=json_schema, max_tokens=max_tokens
            )
        except (LLMQuotaExceededError, LLMRateLimitError) as e:
            quota = isinstance(e, LLMQuotaExceededError)
            metrics.LLM_CALLS.labels("quota" if quota else "rate_limit").inc()
            self.budget.ledger.adjust(hour, -reserved, -1)  # rejected: nothing was generated
            raise
        except Exception:
            # Keeps the reservation: the provider may have counted tokens.
            metrics.LLM_CALLS.labels("error").inc()
            raise
        metrics.LLM_CALLS.labels("ok").inc()
        metrics.LLM_TOKENS.labels("input").inc(resp.input_tokens)
        metrics.LLM_TOKENS.labels("output").inc(resp.output_tokens)
        used = resp.input_tokens + resp.output_tokens
        self.budget.ledger.adjust(hour, used - reserved, 0)
        return resp


class SerialEmbedding:
    """One embedding at a time: the model already uses every core, and a fast tokenizer
    must not be used by two threads at once."""

    def __init__(self, inner: EmbeddingProvider) -> None:
        self.inner = inner
        self.dim = inner.dim
        self.identity = inner.identity
        self._lock = threading.Lock()

    def embed(self, texts: list[str]) -> list[list[float]]:
        with self._lock:
            return self.inner.embed(texts)
