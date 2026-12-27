"""Per-IP rate limits and a request body cap.

Counters live in the memory of the one API process; IPs are never logged or stored.
"""

from __future__ import annotations

import ipaddress
import time
from collections import deque
from collections.abc import Callable
from math import ceil

from starlette.requests import HTTPConnection
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.api.errors import ApiError

MAX_TRACKED = 10_000


class RateLimiter:
    """Sliding windows: every (limit, seconds) rule must allow the call; limit 0 = off."""

    def __init__(
        self, rules: list[tuple[int, float]], clock: Callable[[], float] = time.monotonic
    ) -> None:
        self.rules = [(n, w) for n, w in rules if n > 0]
        self._clock = clock
        self._hits: dict[str, deque[float]] = {}

    def check(self, key: str) -> None:
        """Counts one call of `key`, or raises RATE_LIMITED (a refused call is not counted)."""
        if not self.rules:
            return
        now = self._clock()
        longest = max(w for _, w in self.rules)
        hits = self._hits.setdefault(key, deque())
        while hits and now - hits[0] >= longest:
            hits.popleft()
        wait = 0.0
        for limit, window in self.rules:
            inside = [t for t in hits if now - t < window]
            if len(inside) >= limit:
                wait = max(wait, inside[-limit] + window - now)
        if wait > 0:
            raise ApiError("RATE_LIMITED", retry_after=max(1, ceil(wait)))
        hits.append(now)
        if len(self._hits) > MAX_TRACKED:
            self._purge(now, longest)

    def _purge(self, now: float, longest: float) -> None:
        for k in [k for k, h in self._hits.items() if not h or now - h[-1] >= longest]:
            del self._hits[k]
        while len(self._hits) > MAX_TRACKED:  # still full: forget the oldest entries
            del self._hits[next(iter(self._hits))]


def client_key(conn: HTTPConnection, trusted_proxies: int) -> str:
    """The caller's IP; an IPv6 caller is its /64, which one user can own whole.

    X-Forwarded-For is written by the client too, so it is read only when
    TRUSTED_PROXY_COUNT says how many proxies append to it: the entry the outermost
    trusted proxy added is the caller."""
    host = conn.client.host if conn.client else "unknown"
    if trusted_proxies > 0:
        chain = [p.strip() for p in conn.headers.get("x-forwarded-for", "").split(",") if p.strip()]
        if len(chain) >= trusted_proxies:
            host = chain[-trusted_proxies]
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        return host
    if ip.version == 6:
        if ip.ipv4_mapped:
            return str(ip.ipv4_mapped)
        return str(ipaddress.ip_network((ip, 64), strict=False))
    return str(ip)


class BodySizeLimit:
    """Refuses bodies over `max_bytes` before they are parsed, chunked ones included."""

    def __init__(self, app: ASGIApp, max_bytes: int) -> None:
        self.app = app
        self.max_bytes = max_bytes

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or scope["method"] not in ("POST", "PUT", "PATCH"):
            await self.app(scope, receive, send)
            return
        body = b""
        while True:
            message = await receive()
            if message["type"] != "http.request":
                return  # client went away
            body += message.get("body", b"")
            if len(body) > self.max_bytes:
                await ApiError("BODY_TOO_LARGE").response()(scope, receive, send)
                return
            if not message.get("more_body"):
                break
        sent = False

        async def replay() -> Message:
            nonlocal sent
            if not sent:
                sent = True
                return {"type": "http.request", "body": body, "more_body": False}
            return await receive()

        await self.app(scope, replay, send)
