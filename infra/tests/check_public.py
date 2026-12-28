"""Checks the public site from another machine, as a visitor and as an attacker would.

    python infra/tests/check_public.py my-app.duckdns.org

Sends no question, so no LLM call. Uses up the read limit of your address for a minute.
Options for the test machine (infra/tests/vm): --connect IP instead of DNS, --ca FILE to
trust, --sources A B: two addresses of this machine, to prove that each has its own limit.
Standard library only.
"""

from __future__ import annotations

import argparse
import http.client
import json
import random
import socket
import ssl
import sys
import time

failures: list[str] = []
# Everything that listens in a container, Caddy's admin port, and the local port of nginx.
CLOSED = (2019, 2375, 3000, 5432, 8000, 8080, 8088, 9090, 9100, 9464)
PRIVATE = (
    "/grafana", "/grafana/", "/grafana/login", "/grafana/api/health", "//grafana/login",
    "/%67rafana/login", "/x/../grafana/login", "/x/%2e%2e/grafana/login", "/GRAFANA/login",
    "/metrics", "/api/metrics", "/api/../metrics", "/api/ask/../metrics", "/api//metrics",
    "/prometheus", "/prometheus/api/v1/targets", "/api/ready", "/api/docs", "/api/openapi.json",
)  # fmt: skip


def check(name: str, ok: bool, detail: object = "") -> None:
    print(f"{'ok  ' if ok else 'FAIL'} {name}{'' if ok else f': {detail}'}", flush=True)
    if not ok:
        failures.append(name)


class Site:
    def __init__(self, domain: str, connect: str | None, ca: str | None) -> None:
        self.domain = domain
        self.ip = connect or socket.getaddrinfo(domain, 443, socket.AF_INET)[0][4][0]
        self.tls = ssl.create_default_context(cafile=ca)

    def call(
        self, path: str, *, tls: bool = True, source: str | None = None, host: str | None = None,
        body: bytes | None = None, headers: dict | None = None,
    ) -> tuple[int, dict[str, str], str]:  # fmt: skip
        sock = socket.create_connection(
            (self.ip, 443 if tls else 80),
            timeout=20,
            source_address=(source, 0) if source else None,
        )
        if tls:
            sock = self.tls.wrap_socket(sock, server_hostname=self.domain)
        conn = http.client.HTTPConnection(self.domain)
        conn.sock = sock
        try:
            conn.request(
                "POST" if body is not None else "GET", path, body,
                {"Host": host or self.domain, "Content-Type": "application/json"} | (headers or {}),
            )  # fmt: skip
            r = conn.getresponse()
            text = r.read().decode("utf-8", "replace")
            return r.status, {k.lower(): v for k, v in r.getheaders()}, text
        finally:
            conn.close()

    def port_open(self, port: int) -> bool:
        try:
            socket.create_connection((self.ip, port), timeout=3).close()
            return True
        except OSError:
            return False


def random_ip() -> str:
    return ".".join(str(random.randint(1, 250)) for _ in range(4))


def forged() -> dict[str, str]:
    a = random_ip()
    return {
        "X-Forwarded-For": f"{a}, {random_ip()}", "X-Real-IP": a, "Forwarded": f"for={a}",
        "X-Client-IP": a, "True-Client-IP": a, "CF-Connecting-IP": a,
    }  # fmt: skip


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("domain")
    ap.add_argument("--connect")
    ap.add_argument("--ca")
    ap.add_argument("--sources", nargs=2, default=[None, None])
    args = ap.parse_args()
    site = Site(args.domain, args.connect, args.ca)
    a, b = args.sources

    raw = socket.create_connection((site.ip, 443), timeout=20)
    with site.tls.wrap_socket(raw, server_hostname=args.domain) as s:
        cert = s.getpeercert()
        print(f"     {s.version()}, valid until {cert['notAfter']}")
        check("certificate is valid for the domain", True)  # the handshake checked it

    status, head, _ = site.call("/x?y=1", tls=False)
    check("HTTP goes to HTTPS",
          status in (301, 308) and head.get("location") == f"https://{args.domain}/x?y=1",
          (status, head))  # fmt: skip
    status, head, _ = site.call("/", tls=False, host=site.ip)
    check("the bare address goes to the domain",
          status in (301, 308) and head.get("location") == f"https://{args.domain}/",
          (status, head))  # fmt: skip

    status, head, body = site.call("/")
    check("frontend is served", status == 200 and '<div id="root">' in body, status)
    for name in ("strict-transport-security", "content-security-policy", "x-content-type-options"):
        check(f"header {name}", name in head, head)
    check("no header names the server software", not {"server", "via"} & head.keys(), head)
    status, _, body = site.call("/api/meta", source=a)
    check("API answers", status == 200 and "demo_video_url" in body, (status, body[:80]))
    status, _, body = site.call("/api/articles/129", source=a)
    check("the text of an Article can be read", status == 200 and "Khoản" in body, status)
    status, _, body = site.call("/api/ask", body=b'{"question":" "}', source=a)
    check("empty question refused", "QUESTION_EMPTY" in body, (status, body[:80]))

    for path in PRIVATE:
        status, _, body = site.call(path)
        page = '<div id="root">' in body  # our own page is the answer to any unknown path
        check(f"not reachable: {path}", status in (400, 404) or page, (status, body[:80]))
    open_ports = [p for p in CLOSED if site.port_open(p)]
    check("no other service port is open", not open_ports, open_ports)

    # 70 requests in one minute, each claiming to be somebody else.
    started = time.monotonic()
    codes = [site.call("/api/articles/1", source=a, headers=forged())[0] for _ in range(70)]
    check("the 70 requests fit in one minute", time.monotonic() - started < 50)
    limited = codes.count(429)
    check("forged addresses do not get around the rate limit",
          limited >= 5 and set(codes) <= {200, 429}, codes)  # fmt: skip
    if b:
        status, _, _ = site.call("/api/articles/1", source=b)
        check("another visitor is not affected", status == 200, status)
        status, _, body = site.call("/api/articles/1", source=b, headers={"X-Forwarded-For": a})
        check("nobody can use up the limit of another by claiming the address", status == 200)
        status, _, _ = site.call("/api/articles/1", source=a, headers={"X-Forwarded-For": b})
        check("claiming the address of another does not help", status == 429, status)
    print(json.dumps({"failures": failures}))
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
