"""Prometheus metrics. Served on a port of their own (METRICS_PORT), so the public proxy
has no path that leads to them. No label ever holds a question, an answer or an address:
label values come from fixed sets (route templates, error codes, step names).

Counters live in this process: one uvicorn worker (ADR 0019).
"""

from __future__ import annotations

import logging
import time
from collections.abc import Callable, Iterable
from typing import TYPE_CHECKING

from prometheus_client import (
    CollectorRegistry,
    Counter,
    Gauge,
    Histogram,
    PlatformCollector,
    ProcessCollector,
    start_http_server,
)
from prometheus_client.core import GaugeMetricFamily
from starlette.types import ASGIApp, Message, Receive, Scope, Send

if TYPE_CHECKING:
    from app.rag.guard import Budget
    from app.rag.schemas import AskResponse

log = logging.getLogger(__name__)

REGISTRY = CollectorRegistry()
ProcessCollector(registry=REGISTRY)
PlatformCollector(registry=REGISTRY)

_SECONDS = (0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 0.75, 1, 1.5, 2, 3, 5, 8, 13, 21, 34, 50)

HTTP_SECONDS = Histogram(
    "api_request_seconds",
    "Time to answer an HTTP request; its _count is the number of requests",
    ["method", "route", "status"],
    buckets=_SECONDS,
    registry=REGISTRY,
)
ERRORS = Counter(
    "api_errors", "Error responses by code (app/api/errors.py)", ["code"], registry=REGISTRY
)
STEP_SECONDS = Histogram(
    "ask_step_seconds",
    "Time per step of an answer that was not cached",
    ["step"],
    buckets=_SECONDS,
    registry=REGISTRY,
)
ANSWERS = Counter(
    "ask_answers",
    "Finished questions; reason is empty for an answer",
    ["outcome", "reason"],
    registry=REGISTRY,
)
CACHE = Counter("ask_cache", "Answer cache lookups", ["result"], registry=REGISTRY)
RUNNING = Gauge("ask_running", "Questions being processed", registry=REGISTRY)
WORKERS = Gauge("ask_workers", "Questions that can be processed at once", registry=REGISTRY)
LLM_CALLS = Counter("llm_calls", "Calls of the answer LLM", ["result"], registry=REGISTRY)
LLM_TOKENS = Counter("llm_tokens", "Tokens reported by the LLM", ["kind"], registry=REGISTRY)
FILTERED = Counter(
    "output_filter_sentences",
    "Sentences removed by the output filter",
    ["kind"],
    registry=REGISTRY,
)
FILTER_ANSWERS = Counter(
    "output_filter_answers", "Answers changed by the output filter", ["result"], registry=REGISTRY
)

# Known label values exist from the start, so a rate is right from the first event on.
for _step in ("queue", "embed", "retrieve", "filter", "llm", "total"):
    STEP_SECONDS.labels(_step)
for _r in ("hit", "miss"):
    CACHE.labels(_r)
for _k in ("url", "domain", "email", "phone"):
    FILTERED.labels(_k)
for _r in ("trimmed", "emptied"):
    FILTER_ANSWERS.labels(_r)
for _k in ("input", "output"):
    LLM_TOKENS.labels(_k)
for _r in ("ok", "budget", "quota", "rate_limit", "error"):
    LLM_CALLS.labels(_r)
ANSWERS.labels("answered", "")
ANSWERS.labels("refused", "insufficient_evidence")


class BudgetCollector:
    """Reads what is left at scrape time: the window moves on even when nobody asks."""

    budget: Budget | None = None

    def collect(self) -> Iterable[GaugeMetricFamily]:
        left = GaugeMetricFamily(
            "llm_budget_remaining", "Left of our own 24 h budget", labels=["unit"]
        )
        limit = GaugeMetricFamily("llm_budget_limit", "Our own 24 h budget", labels=["unit"])
        if self.budget is not None:
            for unit, n in (
                ("tokens", self.budget.max_tokens),
                ("requests", self.budget.max_requests),
            ):
                limit.add_metric([unit], n)
            try:
                tokens, requests = self.budget.remaining()
                left.add_metric(["tokens"], tokens)
                left.add_metric(["requests"], requests)
            except Exception as e:  # database down: no value rather than a wrong one
                log.warning("budget metric not available: %s", type(e).__name__)
        yield left
        yield limit


BUDGET = BudgetCollector()
REGISTRY.register(BUDGET)


def record_answer(resp: AskResponse, cached: bool) -> None:
    ANSWERS.labels("refused" if resp.refused else "answered", resp.refusal_reason or "").inc()
    CACHE.labels("hit" if cached else "miss").inc()
    if cached:
        return
    lat = resp.latency_ms
    for step in ("embed", "retrieve", "filter", "llm", "total"):
        ms = getattr(lat, f"{step}_ms")
        if ms > 0:  # a step that did not run is not a fast step
            STEP_SECONDS.labels(step).observe(ms / 1000)


class HttpMetrics:
    """Outermost middleware: times every request by route template."""

    def __init__(self, app: ASGIApp, clock: Callable[[], float] = time.perf_counter) -> None:
        self.app = app
        self._clock = clock

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        started = self._clock()
        status = 500

        async def watch(message: Message) -> None:
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
            await send(message)

        try:
            await self.app(scope, receive, watch)
        finally:
            # The template ("/articles/{number}"), never the path a client made up.
            route = getattr(scope.get("route"), "path", None) or "unmatched"
            method = scope["method"] if scope["method"] in ("GET", "POST") else "other"
            HTTP_SECONDS.labels(method, route, str(status)).observe(self._clock() - started)


def serve(port: int) -> None:
    start_http_server(port, registry=REGISTRY)
    log.info("metrics on port %d", port)
