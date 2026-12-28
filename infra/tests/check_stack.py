"""Checks a running production stack from the outside.

    python infra/tests/check_stack.py [--url http://127.0.0.1:8088] [--ask]

--ask sends one question, which is one LLM call unless the stack has the fake one (CI).
With GRAFANA_ADMIN_PASSWORD in the environment, Grafana's provisioning is checked as well.
Standard library only: it must run on a bare server and in CI. Uses up the read rate limit
of the caller's address for a minute.
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import random
import subprocess
import sys
import time
import urllib.error
import urllib.request

PROJECT = "labor-law-rag-prod"
failures: list[str] = []


def check(name: str, ok: bool, detail: object = "") -> None:
    print(f"{'ok  ' if ok else 'FAIL'} {name}{'' if ok else f': {detail}'}")
    if not ok:
        failures.append(name)


def call(url: str, data: bytes | None = None, **headers: str) -> tuple[int, dict, str]:
    req = urllib.request.Request(
        url, data=data, headers={k.replace("_", "-"): v for k, v in headers.items()}
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return r.status, dict(r.headers), r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers), e.read().decode("utf-8", "replace")


def error_code(body: str) -> str:
    try:
        return json.loads(body)["error"]["code"]
    except (ValueError, KeyError, TypeError):
        return body[:80]


def prometheus(path: str) -> list | dict:
    """Prometheus has no way in from outside, so ask it from inside its container."""
    out = subprocess.run(
        ["docker", "exec", f"{PROJECT}-prometheus-1", "wget", "-qO-",
         f"http://127.0.0.1:9090/api/v1/{path}"], capture_output=True, text=True,
    ).stdout  # fmt: skip
    return json.loads(out)["data"] if out else {}


def check_monitoring(url: str) -> None:
    deadline = time.monotonic() + 40  # two scrapes
    while True:
        targets = prometheus("targets?state=active").get("activeTargets", [])
        up = {t["labels"]["job"] for t in targets if t["health"] == "up"}
        if up == {"api", "node"} or time.monotonic() > deadline:
            break
        time.sleep(3)
    check("Prometheus reads the API and Node Exporter", up == {"api", "node"}, targets)
    password = os.environ.get("GRAFANA_ADMIN_PASSWORD")
    if not password:
        print("     Grafana's provisioning not checked: no GRAFANA_ADMIN_PASSWORD")
        return
    login = "Basic " + base64.b64encode(f"admin:{password}".encode()).decode()

    def grafana(path: str) -> list | dict:
        status, _, body = call(f"{url}/grafana/api/{path}", Authorization=login)
        return json.loads(body) if status == 200 else {}

    sources = [(d["type"], d["url"]) for d in grafana("datasources")]
    check("Grafana queries Prometheus only",
          sources == [("prometheus", "http://prometheus:9090")], sources)  # fmt: skip
    found = [d["uid"] for d in grafana("search?type=dash-db")]
    check("dashboard is provisioned", found == ["labor-law"], found)
    rules = grafana("prometheus/grafana/api/v1/rules").get("data", {}).get("groups", [])
    health = {r["name"]: r["health"] for g in rules for r in g["rules"]}
    check("9 alert rules, none broken", len(health) == 9 and "error" not in health.values(), health)


def random_ip() -> str:
    return ".".join(str(random.randint(1, 250)) for _ in range(4))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://127.0.0.1:8088")
    ap.add_argument("--ask", action="store_true", help="also ask one question")
    args = ap.parse_args()
    url = args.url.rstrip("/")

    status, headers, body = call(url + "/")
    check("frontend is served", status == 200 and '<div id="root">' in body, status)
    for name in ("Content-Security-Policy", "X-Content-Type-Options", "Referrer-Policy",
                 "X-Frame-Options", "Permissions-Policy"):  # fmt: skip
        check(f"header {name}", name in headers, headers)
    asset = body.split('src="')[1].split('"')[0]
    status, headers, _ = call(url + asset)
    check("assets carry the headers too", status == 200 and "Content-Security-Policy" in headers)
    for font in ("be-vietnam-pro", "source-serif-4"):
        status, _, text = call(f"{url}/assets/{font}-LICENSE.txt")
        check(f"license of {font} is served",
              status == 200 and "SIL OPEN FONT LICENSE" in text, status)  # fmt: skip

    status, headers, body = call(url + "/api/meta")
    check("API behind the proxy", status == 200 and "source" in body, status)
    check("API responses carry the headers", "X-Content-Type-Options" in headers, headers)

    for path in ("/api/metrics", "/api/ready", "/api/docs", "/api/openapi.json",
                 "/api/articles/1/x", "/api/ask/../metrics", "/api//metrics"):  # fmt: skip
        status, _, body = call(url + path)
        # The frontend's page is the answer for any unknown path outside /api/.
        hidden = status == 404 or '<div id="root">' in body
        check(f"not reachable: {path}", hidden, (status, body[:80]))
    for path in ("/metrics", "/prometheus", "/api/v1/query?query=up"):
        _, _, body = call(url + path)
        check(f"not reachable: {path}", "process_" not in body and '"status":"success"' not in body)
    status, _, _ = call(url + "/grafana/api/search")
    check("Grafana needs a login", status == 401, status)

    status, _, body = call(url + "/api/ask", b"x" * 70_000, Content_Type="application/json")
    check(
        "large body refused",
        (status, error_code(body)) == (413, "BODY_TOO_LARGE"),
        (status, body[:80]),
    )
    status, _, body = call(url + "/api/ask", b'{"question":"  "}', Content_Type="application/json")
    check("empty question refused", error_code(body) == "QUESTION_EMPTY", (status, body[:80]))

    if args.ask:
        question = json.dumps({"question": "Thử việc tối đa bao lâu?"}).encode()
        status, _, body = call(url + "/api/ask", question, Content_Type="application/json")
        check("a question gets an answer", status == 200 and "answer" in body, (status, body[:200]))
    check_monitoring(url)

    # Published ports: nginx only, on the loopback address.
    ps = subprocess.run(
        ["docker", "ps", "--filter", f"label=com.docker.compose.project={PROJECT}", "--format",
         "{{.Names}}|{{.Ports}}"], capture_output=True, text=True, check=True,
    ).stdout.splitlines()  # fmt: skip
    ports = [p for p in ps if "->" in p]
    check("one published port, loopback only",
          len(ports) == 1 and "nginx" in ports[0] and "|127.0.0.1:" in ports[0],
          ports)  # fmt: skip
    for name in (p.split("|")[0] for p in ps):
        top = subprocess.run(
            ["docker", "top", name, "-eo", "pid,uid"], capture_output=True, text=True
        )
        users = {line.split()[1] for line in top.stdout.splitlines()[1:]}
        check(f"no root process in {name}", bool(users) and "0" not in users, users or top.stderr)

    # A caller who invents a new address for every request is still one caller.
    # (All of them inside one minute, or the limit would not apply: use an IPv4 address,
    # `localhost` costs 2 s per connection on Windows.)
    codes = []
    started = time.monotonic()
    for _ in range(70):
        fake = random_ip()
        status, _, body = call(
            url + "/api/articles/1", X_Forwarded_For=f"{fake}, {random_ip()}", X_Real_IP=fake,
            Forwarded=f"for={fake}", X_Client_IP=fake, True_Client_IP=fake,
        )  # fmt: skip
        codes.append(status)
    limited = codes.count(429)
    check("the 70 requests fit in one minute", time.monotonic() - started < 50)
    check("forged addresses do not get around the rate limit",
          limited >= 5 and set(codes) <= {200, 429},
          f"{limited} of {len(codes)} requests refused")  # fmt: skip
    print(f"     {codes.count(200)} served, {limited} refused with 70 forged addresses")

    print(f"\n{len(failures)} failure(s)")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
