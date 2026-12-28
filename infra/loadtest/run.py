"""Load test of the production containers with a simulated LLM.

    docker compose -f compose.prod.yml build          # once, and the model volume must exist
    docker compose -f compose.prod.yml stop           # they share the machine
    python infra/loadtest/run.py [--seconds 30]      # about 12 minutes

Starts its own project (labor-law-rag-load, port 8089, own database), asks the 56 dev
questions through nginx, removes the project. Closed loop: a "user" sends the next question
the moment the answer arrives, which is far more than a person does. The LLM waits as long
as Groq really did (llm_latencies.json) and has no quota. No key, no call to Groq.

A level passes if at most 1 % of the requests fail and p95 is at most 5 s (fixed before the
first run). Writes eval/load/<date>.json and .md. Standard library only.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import platform
import random
import re
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PROJECT = "labor-law-rag-load"
URL = "http://127.0.0.1:8089"
MAX_ERRORS, MAX_P95 = 0.01, 5.0
WARMUP = 4.0
PLAN = [  # ASK_MAX_CONCURRENCY, users
    (4, [1, 2, 4, 8, 12, 16, 24, 32]),
    (8, [8, 16, 24, 32]),
    (16, [16, 32]),
]
STEPS = ("queue", "embed", "retrieve", "llm", "total")


def compose(*args: str, **env: str) -> str:
    dummy = {"POSTGRES_PASSWORD": "load", "GRAFANA_ADMIN_PASSWORD": "x", "LLM_API_KEY": "x"}
    r = subprocess.run(
        ["docker", "compose", "-p", PROJECT, "-f", "compose.prod.yml",
         "-f", "infra/loadtest/compose.yml", *args],
        cwd=ROOT, env=os.environ | dummy | {"HTTP_PORT": "8089"} | env,
        capture_output=True, text=True, encoding="utf-8",
    )  # fmt: skip
    if r.returncode:
        sys.exit(f"docker compose {' '.join(args)} failed:\n{r.stderr[-3000:]}")
    return r.stdout


def in_api(code: str) -> str:
    return compose("exec", "-T", "api", "python", "-c", code)


def step_sums() -> dict[str, tuple[float, float]]:
    text = in_api(
        "import urllib.request as u; print(u.urlopen('http://127.0.0.1:9464').read().decode())"
    )
    found = re.findall(r'ask_step_seconds_(sum|count)\{step="(\w+)"\} (\S+)', text)
    values = {(step, kind): float(v) for kind, step, v in found}
    return {s: (values[s, "sum"], values[s, "count"]) for s in STEPS}


def memory() -> dict[str, int]:
    """MiB held by the API process: allocated, and that plus the mapped model file. The
    container's own counter misses the model when another container read the file first."""
    status = in_api("print(open('/proc/1/status').read())")
    rss = {k: int(v) for k, v in re.findall(r"^Rss(Anon|File):\s+(\d+) kB", status, re.M)}
    return {"anon": rss["Anon"] >> 10, "anon_and_model": (rss["Anon"] + rss["File"]) >> 10}


class CpuSampler(threading.Thread):
    """Mean CPU per container, in cores."""

    def __init__(self) -> None:
        super().__init__(daemon=True)
        self.samples: dict[str, list[float]] = {}
        self.stop = threading.Event()

    def run(self) -> None:
        while not self.stop.is_set():
            out = subprocess.run(
                ["docker", "stats", "--no-stream", "--format", "{{.Name}} {{.CPUPerc}}"],
                capture_output=True, text=True,
            ).stdout  # fmt: skip
            for line in out.splitlines():
                name, cpu = line.split()
                group = name.removeprefix(PROJECT + "-") if PROJECT in name else "other projects"
                self.samples.setdefault(group, []).append(float(cpu.rstrip("%")) / 100)

    def means(self) -> dict[str, float]:
        rounds = max((len(v) for k, v in self.samples.items() if k != "other projects"), default=1)
        return {k: round(sum(v) / rounds, 2) for k, v in sorted(self.samples.items())}


def ask(question: str) -> tuple[str, float]:
    req = urllib.request.Request(
        URL + "/api/ask",
        json.dumps({"question": question}).encode(),
        {"Content-Type": "application/json"},
    )
    started = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=70) as r:
            json.loads(r.read())
            result = "ok"
    except urllib.error.HTTPError as e:
        result = json.loads(e.read())["error"]["code"]
    except OSError as e:
        result = type(e).__name__
    return result, time.perf_counter() - started


def percentile(values: list[float], p: float) -> float:
    values = sorted(values)
    return values[min(len(values) - 1, int(p * len(values)))] if values else 0.0


def level(users: int, seconds: float, questions: list[str]) -> dict:
    results: list[tuple[str, float]] = []  # requests sent in the measured time
    finished: list[float] = []  # answers received in the measured time
    begin = time.perf_counter() + WARMUP
    end = begin + seconds

    def user(seed: int) -> None:
        rng = random.Random(seed)
        time.sleep(rng.random())
        while (now := time.perf_counter()) < end:
            r = ask(rng.choice(questions))
            if now >= begin:
                results.append(r)
            if r[0] == "ok" and begin <= time.perf_counter() < end:
                finished.append(r[1])
            if r[0] != "ok":
                time.sleep(1)  # nobody retries in a tight loop

    threads = [threading.Thread(target=user, args=(i,)) for i in range(users)]
    cpu = CpuSampler()
    for t in threads:
        t.start()
    time.sleep(WARMUP)
    before = step_sums()
    cpu.start()
    for t in threads:
        t.join()
    if time.perf_counter() > end + 75:  # no request takes longer than 70 s
        sys.exit("the machine was asleep during the run: nothing written, run it again")
    cpu.stop.set()
    after = step_sums()
    cpu.join()
    ok = [s for r, s in results if r == "ok"]
    errors = Counter(r for r, _ in results if r != "ok")
    row = {
        "users": users,
        "measured_s": round(seconds),
        "requests": len(results),
        "errors": dict(errors),
        "error_rate": round(sum(errors.values()) / max(1, len(results)), 4),
        "answers_per_minute": round(60 * len(finished) / seconds, 1),
        "p50_s": round(percentile(ok, 0.5), 2),
        "p95_s": round(percentile(ok, 0.95), 2),
        "mean_step_ms": {
            s: round(1000 * (after[s][0] - before[s][0]) / max(1, after[s][1] - before[s][1]))
            for s in STEPS
        },
        "cpu_cores": cpu.means(),
        "api_memory_mib": memory(),
    }
    row["pass"] = bool(ok) and row["error_rate"] <= MAX_ERRORS and row["p95_s"] <= MAX_P95
    return row


def keep_awake() -> None:
    """A laptop that falls asleep ruins the run. Ends with this process; changes no setting."""
    if sys.platform == "win32":
        import ctypes

        ctypes.windll.kernel32.SetThreadExecutionState(0x80000001)


def machine() -> dict:
    info = json.loads(
        subprocess.run(["docker", "info", "--format", "{{json .}}"], capture_output=True).stdout
    )
    cpu = platform.processor()
    if sys.platform == "win32":
        import winreg

        key = r"HARDWARE\DESCRIPTION\System\CentralProcessor\0"
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, key) as k:
            cpu = winreg.QueryValueEx(k, "ProcessorNameString")[0].strip()
    others = subprocess.run(
        ["docker", "ps", "--format", '{{.Label "com.docker.compose.project"}}'],
        capture_output=True, text=True,
    ).stdout.split()  # fmt: skip
    return {
        "cpu": cpu,
        "docker_cpus": info["NCPU"],
        "docker_memory_gib": round(info["MemTotal"] / 2**30, 1),
        "docker": f"{info['ServerVersion']} on {info['OperatingSystem']}",
        "host": platform.platform(),
        "containers_of_other_projects_running": sum(p != PROJECT for p in others),
    }


def report(res: dict) -> str:
    m = res["machine"]
    out = [
        "# Load test with a simulated LLM", "",
        "Produced by `python infra/loadtest/run.py` (method in its docstring). Reading: "
        "[docs/load-test.md](../../docs/load-test.md).", "",
        f"- run at: {res['run_at']}, at least {res['seconds']:g} s per row, "
        f"longer for few users, after {WARMUP:g} s of warm-up",
        f"- machine: {m['cpu']}, {m['host']}; Docker {m['docker']} with {m['docker_cpus']} CPUs "
        f"and {m['docker_memory_gib']} GiB; {m['containers_of_other_projects_running']} "
        "containers of other projects were running",
        f"- a row passes with at most {MAX_ERRORS:.0%} failed requests and p95 at most "
        f"{MAX_P95:g} s", "",
    ]  # fmt: skip
    for c in res["configs"]:
        out += [
            f"## ASK_MAX_CONCURRENCY={c['workers']}", "",
            "| users | requests | failed | answers/min | p50 s | p95 s | pass | mean ms: queue, "
            "embed (with its wait), retrieve, LLM | CPU cores: API, db "
            "| API MiB: own, with model |",
            "|---|---|---|---|---|---|---|---|---|---|",
        ]  # fmt: skip
        for r in c["levels"]:
            s, cpu, mem = r["mean_step_ms"], r["cpu_cores"], r["api_memory_mib"]
            failed = ", ".join(f"{n} {k}" for k, n in r["errors"].items()) or "0"
            out.append(
                f"| {r['users']} | {r['requests']} | {failed} | {r['answers_per_minute']} "
                f"| {r['p50_s']} | {r['p95_s']} | {'yes' if r['pass'] else '**no**'} "
                f"| {s['queue']}, {s['embed']}, {s['retrieve']}, {s['llm']} "
                f"| {cpu.get('api-1', 0)}, {cpu.get('db-1', 0)} "
                f"| {mem['anon']}, {mem['anon_and_model']} |"
            )
        out.append("")
    return "\n".join(out)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seconds", type=float, default=30)
    ap.add_argument("--quick", action="store_true", help="one short level, nothing written")
    ap.add_argument("--users", help="only the default number of workers, with e.g. 1,2,4,8 users")
    ap.add_argument("--name", help="added to the file name, e.g. for another machine")
    args = ap.parse_args()
    lines = (ROOT / "eval/datasets/qa_v3.jsonl").read_text("utf-8").splitlines()
    items = [json.loads(line) for line in lines if line.strip()]
    questions = [i["question"] for i in items if i.get("split") == "dev"]
    keep_awake()
    plan = [(4, [2])] if args.quick else PLAN
    if args.users:
        plan = [(4, [int(n) for n in args.users.split(",")])]
    seconds = 5 if args.quick else args.seconds
    res: dict = {
        "run_at": dt.datetime.now(dt.UTC).isoformat(timespec="seconds"),
        "seconds": seconds,
        "machine": machine(),
        "configs": [],
    }
    try:
        for workers, levels in plan:
            compose("up", "-d", "--wait", "nginx", ASK_MAX_CONCURRENCY=str(workers))
            rows = []
            for users in levels:
                # Long enough for about 100 answers: with 16, p95 is simply the slowest one.
                rows.append(level(users, max(seconds, seconds * 6 / users), questions))
                print(workers, json.dumps(rows[-1]), flush=True)
            res["configs"].append({"workers": workers, "levels": rows})
    finally:
        compose("down", "--volumes")  # the model volume is external: it stays
    if not args.quick:
        out = ROOT / "eval/load" / "-".join(filter(None, (res["run_at"][:10], args.name)))
        out.parent.mkdir(exist_ok=True)
        out.with_suffix(".json").write_text(json.dumps(res, indent=1) + "\n", "utf-8", newline="\n")
        out.with_suffix(".md").write_text(report(res), "utf-8", newline="\n")
        print(f"wrote {out}.md")
    return 0


if __name__ == "__main__":
    sys.exit(main())
