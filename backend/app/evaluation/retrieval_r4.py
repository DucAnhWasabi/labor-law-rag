"""Retrieval experiment R4 (ADR 0013): rerank fewer candidates, straight from dense.
No LLM is called.

    python -m app.evaluation.retrieval_r4 --split dev [--run-id ID] [--dataset PATH]

    R0          bge-m3 dense, exact cosine (pgvector): the baseline retrieval
    R4-N        dense top N (10, 15, 20) reranked by bge-reranker-v2-m3 (full precision)
    R4-N-int8   the same with the reranker's Linear layers dynamically quantized to int8

R3 (ADR 0013) reranked the top 30 of the hybrid list; R4 reranks 10 to 20 dense
candidates, with no BM25. Each config keeps its top 8. Same metrics, bootstrap and paired
comparisons as `retrieval_eval`, each R4 config against R0.

Latency of a config: embedding + dense search + its own reranking, per question. All
configs run on each question one after the other in the same process, after one warm-up
call of each reranker; run it with no other heavy work on the machine.

Choice rule, fixed before the run:
    a config qualifies if its p95 retrieval latency is <= 3000 ms AND its MRR is higher
    than R0's with a paired bootstrap 95% CI that does not contain 0 (lower bound > 0);
    among those, the highest MRR, then the lower p95. If none qualifies, keep R0.

Also reported: Recall@5 of each R4 config against Recall@8 of R0 (paired), to see
whether the model could be given 5 clauses instead of 8.

`--configs R4-10-int8` (comma-separated) measures only those configs, and loads only
the rerankers they need, so the process holds bge-m3 and that reranker alone. The same
rule is applied to them. Memory of the machine is sampled every 0.5 s during the whole
run (/proc/meminfo, /proc/vmstat: available memory, swap used, pages swapped in / out),
to show whether latency was measured under memory pressure.

Output: eval/runs/<run_id>/ config.json, rankings.jsonl, metrics.json, report.md.
The test split is refused unless --allow-test is given.
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import sys
import time
from collections.abc import Callable, Sequence
from pathlib import Path

from app.evaluation import dataset as ds
from app.evaluation import metrics as m
from app.evaluation.dataset import EvalItem
from app.evaluation.retrieval_eval import (
    FLIP_METRICS,
    METRICS,
    TOP_K,
    _ci,
    _diff,
    _mb,
    _ms,
    flips,
    paired_diff,
    per_question,
    r0_check,
    rss_mb,
)

POOLS = (10, 15, 20)
QUANTS = ("", "int8")
MAX_P95_MS = 3000.0


def name(pool: int, quant: str) -> str:
    return f"R4-{pool}" + (f"-{quant}" if quant else "")


R4_CONFIGS = tuple(name(p, q) for q in QUANTS for p in POOLS)
CONFIGS = ("R0", *R4_CONFIGS)
DESCRIPTIONS = {
    "R0": "dense bge-m3 (baseline)",
    **{
        name(p, q): f"dense top {p} reranked by bge-reranker-v2-m3"
        + (" (dynamic int8)" if q else " (full precision)")
        for q in QUANTS
        for p in POOLS
    },
}


def parse(config: str) -> tuple[int, str]:
    """ "R4-10-int8" -> (10, "int8")."""
    parts = config.split("-")
    if config not in R4_CONFIGS:
        raise ValueError(f"unknown config {config!r}; one of {', '.join(R4_CONFIGS)}")
    return int(parts[1]), (parts[2] if len(parts) > 2 else "")


def stages(config: str) -> tuple[str, ...]:
    base = ("embed_ms", "dense_ms")
    return base if config == "R0" else (*base, f"rerank_{config}_ms")


# ----- metrics ------------------------------------------------------------------------
def choose(
    summary: dict[str, dict], vs_r0: dict[str, dict], r4: Sequence[str] = R4_CONFIGS
) -> dict:
    """The fixed rule; returns {"choice", "qualified", "reasons"}."""
    reasons, qualified = {}, []
    for c in r4:
        p95 = summary[c]["latency_ms"]["p95"]
        lo = vs_r0[c]["mrr"]["ci95"][0]
        fast = p95 is not None and p95 <= MAX_P95_MS
        better = lo is not None and lo > 0
        reasons[c] = {"p95_ok": fast, "mrr_ci_above_0": better}
        if fast and better:
            qualified.append(c)
    if not qualified:
        return {"choice": "R0", "qualified": [], "reasons": reasons}
    best = max(
        qualified,
        key=lambda c: (summary[c]["mrr"]["mean"], -summary[c]["latency_ms"]["p95"]),
    )
    return {"choice": best, "qualified": qualified, "reasons": reasons}


def compute(
    items: Sequence[EvalItem], rows: dict[str, dict], r4: Sequence[str] = R4_CONFIGS
) -> dict:
    """`rows`: item id -> {"rankings": {config: [chunk ids]}, "timing": {stage: ms}}."""
    r4 = tuple(r4)
    configs = ("R0", *r4)
    scored = [i for i in items if i.answerable and i.id in rows]
    ids = [i.id for i in scored]
    values = {
        c: [per_question(rows[i.id]["rankings"][c], i.gold_chunks) for i in scored] for c in configs
    }
    summary: dict[str, dict] = {}
    for c in configs:
        s = {k: m.bootstrap_ci([v[k] for v in values[c]]).as_dict() for k in METRICS}
        lat = [sum(rows[i]["timing"][st] for st in stages(c)) for i in ids]
        s["latency_ms"] = {
            "p50": m.percentile(lat, 50),
            "p95": m.percentile(lat, 95),
            "n": len(lat),
        }
        summary[c] = s
    r0 = values["R0"]
    vs_r0 = {
        c: {k: paired_diff([v[k] for v in values[c]], [v[k] for v in r0]) for k in METRICS}
        for c in r4
    }
    flip = {
        c: {k: flips(ids, [v[k] for v in values[c]], [v[k] for v in r0]) for k in FLIP_METRICS}
        for c in r4
    }
    five_vs_eight = {
        c: paired_diff([v["recall@5"] for v in values[c]], [v["recall@8"] for v in r0]) for c in r4
    }
    return {
        "n_questions": len(ids),
        "summary": summary,
        "vs_r0": vs_r0,
        "flips": flip,
        "recall5_vs_r0_recall8": five_vs_eight,
        "rule": choose(summary, vs_r0, r4),
        "configs": list(configs),
        "per_question": {i: {c: values[c][n] for c in configs} for n, i in enumerate(ids)},
    }


# ----- report -------------------------------------------------------------------------
def to_markdown(result: dict, config: dict) -> str:
    s = result["summary"]
    rule = result["rule"]
    configs = result.get("configs", list(CONFIGS))
    lines = [
        f"# Retrieval experiment R4 {config['run_id']}",
        "",
        f"- produced by `python -m app.evaluation.retrieval_r4 --split {config['split']}"
        + (
            f" --configs {','.join(result['configs'][1:])}`"
            if result.get("configs") and len(result["configs"]) - 1 < len(R4_CONFIGS)
            else "`"
        )
        + " "
        f"(dataset {config['dataset']}, sha256 {config['dataset_sha256'][:12]})",
        f"- git commit: {config['git_commit']}; dirty: {config['git_dirty']}",
        f"- {result['n_questions']} answerable verified {config['split']} questions; "
        f"top {TOP_K} kept per config; no LLM call",
        f"- embedding {config['embedding']}; reranker {config['reranker']}; "
        f"torch threads {config['torch_threads']}",
        "",
        "Mean [bootstrap 95% CI]. Latency = embedding + dense search + the config's reranking.",
        "",
        "## Configs",
        "",
        "| config | " + " | ".join(METRICS) + " | latency p50 / p95 ms |",
        "|---" * (len(METRICS) + 2) + "|",
    ]
    for c in configs:
        lat = s[c]["latency_ms"]
        lines.append(
            f"| {c} | "
            + " | ".join(_ci(s[c][k]) for k in METRICS)
            + f" | {lat['p50']:.0f} / {lat['p95']:.0f} |"
        )
    lines += ["", *(f"- {c}: {DESCRIPTIONS[c]}" for c in configs), ""]
    lines += [
        "## Choice (rule fixed before the run)",
        "",
        f"Qualifies: p95 <= {MAX_P95_MS:.0f} ms and MRR - R0 with a paired 95% CI above 0; "
        "then highest MRR, then lower p95; none qualifies -> R0.",
        "",
        "| config | p95 <= 3 s | MRR CI above 0 |",
        "|---|---|---|",
        *(
            f"| {c} | {'yes' if r['p95_ok'] else 'no'} | {'yes' if r['mrr_ci_above_0'] else 'no'} |"
            for c, r in rule["reasons"].items()
        ),
        "",
        f"**Choice: {rule['choice']}**"
        + ("" if rule["qualified"] else " (no R4 config qualifies; R0 is kept)."),
        "",
        "## Against R0 (same questions): mean difference [paired bootstrap 95% CI]",
        "",
        "| pair | " + " | ".join(METRICS) + " |",
        "|---" * (len(METRICS) + 1) + "|",
    ]
    for c, d in result["vs_r0"].items():
        lines.append(f"| {c} - R0 | " + " | ".join(_diff(d[k]) for k in METRICS) + " |")
    lines += [
        "",
        "## Recall@5 of R4 against Recall@8 of R0 (5 clauses to the model instead of 8)",
        "",
        "| config | Recall@5 | R0 Recall@8 | difference [paired 95% CI] |",
        "|---|---|---|---|",
    ]
    for c, d in result["recall5_vs_r0_recall8"].items():
        lines.append(f"| {c} | {_ci(s[c]['recall@5'])} | {_ci(s['R0']['recall@8'])} | {_diff(d)} |")
    lines += ["", "## Questions that change against R0", ""]
    for c, f in result["flips"].items():
        for k in FLIP_METRICS:
            up = ", ".join(f[k]["miss_to_hit"]) or "none"
            down = ", ".join(f[k]["hit_to_miss"]) or "none"
            lines.append(f"- {c}, {k}: miss → hit: {up}; hit → miss: {down}")
    lines += [
        "",
        "## Latency per stage (ms, per question)",
        "",
        "| stage | p50 | p95 |",
        "|---|---|---|",
        *(
            f"| {st} | {v['p50']:.1f} | {v['p95']:.1f} |"
            for st, v in result["stage_latency_ms"].items()
        ),
    ]
    mon = config.get("memory_monitor")
    if mon:
        lines += [
            "",
            "## Machine memory during the run (sampled every 0.5 s)",
            "",
            "| | value |",
            "|---|---|",
            f"| memory total (MB) | {_mb(mon['mem_total_mb'])} |",
            f"| available at start / lowest (MB) | {_mb(mon['available_start_mb'])} / "
            f"{_mb(mon['available_min_mb'])} |",
            f"| swap total (MB) | {_mb(mon['swap_total_mb'])} |",
            f"| swap used at start / highest (MB) | {_mb(mon['swap_used_start_mb'])} / "
            f"{_mb(mon['swap_used_max_mb'])} |",
            f"| pages swapped in / out during loading | {mon['load']['pswpin']} / "
            f"{mon['load']['pswpout']} |",
            f"| pages swapped in / out during the timed questions | "
            f"{mon['timed']['pswpin']} / {mon['timed']['pswpout']} |",
            f"| samples | {mon['samples']} |",
        ]
    ram = config["ram_mb"]
    lines += [
        "",
        "## Memory (resident set of the process, MB)",
        "",
        "| after loading | RSS |",
        "|---|---|",
        *(f"| {k} | {_mb(v)} |" for k, v in ram["steps"].items()),
        f"| peak (VmHWM) | {_mb(ram['peak'])} |",
        "",
        f"Load time (s): {', '.join(f'{k} {v:.1f}' for k, v in config['load_s'].items())}.",
        "",
        f"R0 check: {config['r0_check']}",
        "",
        f"Machine: {config['machine']}",
        "",
    ]
    return "\n".join(lines)


# ----- running ------------------------------------------------------------------------
def rank_one(
    question: str,
    *,
    embed: Callable[[str], list[float]],
    dense: Callable[[list[float], int], list[str]],
    rerankers: dict[str, Callable[[str, list[str]], list[str]]],
    r4: Sequence[str] = R4_CONFIGS,
) -> tuple[dict[str, list[str]], dict[str, float]]:
    """The rankings of one question and the time of each stage. `rerankers`: quant ->
    rerank function (ids in, ids out, best first); `r4`: the R4 configs to run."""
    t: dict[str, float] = {}
    t0 = time.perf_counter()
    vector = embed(question)
    t["embed_ms"] = _ms(t0)
    t0 = time.perf_counter()
    r0 = dense(vector, max(max(parse(c)[0] for c in r4), TOP_K))
    t["dense_ms"] = _ms(t0)
    out = {"R0": r0[:TOP_K]}
    for c in r4:
        p, q = parse(c)
        t0 = time.perf_counter()
        out[c] = rerankers[q](question, r0[:p])[:TOP_K]
        t[f"rerank_{c}_ms"] = _ms(t0)
    return out, t


# ----- memory of the machine ----------------------------------------------------------
def read_meminfo(text: str) -> dict[str, float]:
    """MB values of /proc/meminfo (kB lines)."""
    out = {}
    for line in text.splitlines():
        k, _, v = line.partition(":")
        parts = v.split()
        if parts and parts[0].isdigit():
            out[k.strip()] = int(parts[0]) / 1024
    return out


def read_vmstat(text: str) -> dict[str, int]:
    out = {}
    for line in text.splitlines():
        k, _, v = line.partition(" ")
        if k in ("pswpin", "pswpout") and v.strip().isdigit():
            out[k] = int(v)
    return out


class MemoryMonitor:
    """Samples /proc/meminfo and /proc/vmstat in a thread (Linux; elsewhere: no data)."""

    def __init__(self, interval_s: float = 0.5, root: Path = Path("/proc")) -> None:
        import threading

        self.interval_s = interval_s
        self.root = root
        self.samples: list[dict] = []
        self.marks: dict[str, dict[str, int]] = {}
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._loop, daemon=True)

    def sample(self) -> dict | None:
        try:
            mem = read_meminfo((self.root / "meminfo").read_text())
            vm = read_vmstat((self.root / "vmstat").read_text())
        except OSError:
            return None
        s = {
            "available_mb": mem.get("MemAvailable"),
            "total_mb": mem.get("MemTotal"),
            "swap_total_mb": mem.get("SwapTotal"),
            "swap_used_mb": (mem.get("SwapTotal", 0) - mem.get("SwapFree", 0)),
            **vm,
        }
        self.samples.append(s)
        return s

    def mark(self, label: str) -> None:
        s = self.sample() or {}
        self.marks[label] = {k: s.get(k, 0) for k in ("pswpin", "pswpout")}

    def _loop(self) -> None:
        while not self._stop.wait(self.interval_s):
            self.sample()

    def start(self) -> MemoryMonitor:
        self.mark("start")
        self._thread.start()
        return self

    def stop(self) -> dict | None:
        self._stop.set()
        self._thread.join(timeout=5)
        self.mark("end")
        if not self.samples:
            return None
        first = self.samples[0]

        def delta(a: str, b: str) -> dict[str, int]:
            return {k: self.marks[b][k] - self.marks[a][k] for k in ("pswpin", "pswpout")}

        return {
            "samples": len(self.samples),
            "mem_total_mb": first["total_mb"],
            "available_start_mb": first["available_mb"],
            "available_min_mb": min(x["available_mb"] for x in self.samples),
            "swap_total_mb": first["swap_total_mb"],
            "swap_used_start_mb": first["swap_used_mb"],
            "swap_used_max_mb": max(x["swap_used_mb"] for x in self.samples),
            "load": delta("start", "loaded"),
            "timed": delta("loaded", "end"),
        }


def stage_latency(rows: dict[str, dict]) -> dict:
    keys = list(next(iter(rows.values()))["timing"]) if rows else []
    return {
        st: {
            "p50": m.percentile([r["timing"][st] for r in rows.values()], 50),
            "p95": m.percentile([r["timing"][st] for r in rows.values()], 95),
        }
        for st in keys
    }


def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--split", required=True, choices=ds.SPLITS)
    ap.add_argument("--run-id")
    ap.add_argument("--dataset", type=Path)
    ap.add_argument("--baseline-run", default="20261225-dev-baseline")
    ap.add_argument("--allow-test", action="store_true")
    ap.add_argument("--configs", help="comma-separated R4 configs (default: all six)")
    args = ap.parse_args(argv)
    if args.split == "test" and not args.allow_test:
        print("Refusing to run the test split without --allow-test.")
        return 1
    r4 = tuple(c.strip() for c in args.configs.split(",")) if args.configs else R4_CONFIGS
    for c in r4:
        parse(c)
    quants = sorted({parse(c)[1] for c in r4})

    import os
    import platform

    import torch

    from app.config import get_settings
    from app.db import get_engine
    from app.evaluation.run import git_commit
    from app.law.chunks import build_chunks
    from app.law.loader import load_law
    from app.providers import get_embedding_provider, get_reranker_provider
    from app.rag.retrieval import PgVectorRetriever

    s = get_settings()
    eval_dir = Path(s.eval_dir)
    path = args.dataset or ds.default_path(eval_dir)
    items = [i for i in ds.load(path) if i.split == args.split and i.verified]
    run_id = args.run_id or f"{dt.datetime.now().strftime('%Y%m%d-%H%M')}-retrieval-r4-{args.split}"
    run_dir = eval_dir / "runs" / run_id
    if (run_dir / "config.json").exists():
        print(f"{run_dir} exists; pick another --run-id")
        return 1

    monitor = MemoryMonitor().start()
    ram: dict[str, float | None] = {"start": rss_mb()[0]}
    load_s: dict[str, float] = {}
    loaded = load_law(s.law_raw_dir)
    chunks = build_chunks(loaded.law, loaded.meta)
    by_id = {c.chunk_id: c for c in chunks}
    ram["law chunks"] = rss_mb()[0]
    t0 = time.perf_counter()
    embedder = get_embedding_provider(s)
    load_s["embedding model"] = time.perf_counter() - t0
    ram["embedding model"] = rss_mb()[0]
    retriever = PgVectorRetriever(get_engine(), embedder.identity)
    rerankers = {}
    for q in quants:
        t0 = time.perf_counter()
        provider = get_reranker_provider(s.model_copy(update={"reranker_quantize": q}))
        label = f"reranker {q or 'full precision'}"
        load_s[label] = time.perf_counter() - t0
        ram[label] = rss_mb()[0]

        def rerank(question: str, ids: list[str], provider=provider) -> list[str]:
            res = provider.rerank(question, [by_id[i].embed_text for i in ids])
            return [ids[r.index] for r in res]

        rerank("khởi động", [chunks[0].chunk_id, chunks[1].chunk_id])  # warm-up, not timed
        rerankers[q] = rerank

    monitor.mark("loaded")
    rows: dict[str, dict] = {}
    for n, item in enumerate(items, 1):
        rankings, timing = rank_one(
            item.question,
            embed=lambda q: embedder.embed([q])[0],
            dense=lambda v, k: [h.chunk.chunk_id for h in retriever.search(v, k)],
            rerankers=rerankers,
            r4=r4,
        )
        rows[item.id] = {"id": item.id, "type": item.type, "rankings": rankings, "timing": timing}
        slow = max(v for k, v in timing.items() if k.startswith("rerank_"))
        print(f"{n}/{len(items)} {item.id}: slowest rerank {slow:.0f} ms")
    ram_info = {"steps": ram, "peak": rss_mb()[1]}
    memory = monitor.stop()

    commit, dirty = git_commit()
    try:
        rel = str(path.resolve().relative_to(eval_dir.resolve())).replace("\\", "/")
    except ValueError:
        rel = str(path)
    config = {
        "run_id": run_id,
        "created_at": dt.datetime.now(dt.UTC).isoformat(timespec="seconds"),
        "kind": "retrieval-r4",
        "split": args.split,
        "dataset": rel,
        "dataset_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "git_commit": commit,
        "git_dirty": dirty,
        "embedding": embedder.identity.key,
        "reranker": f"{s.reranker_provider}:{s.reranker_model}@{s.reranker_model_revision}",
        "top_k": TOP_K,
        "pools": sorted({parse(c)[0] for c in r4}),
        "quantizations": [q or "none" for q in quants],
        "max_p95_ms": MAX_P95_MS,
        "configs": {c: DESCRIPTIONS[c] for c in ("R0", *r4)},
        "memory_monitor": memory,
        "torch_threads": torch.get_num_threads(),
        "machine": f"{platform.machine()}, {os.cpu_count()} logical CPUs visible to the container",
        "ram_mb": ram_info,
        "load_s": load_s,
        "r0_check": r0_check(rows, eval_dir / "runs" / args.baseline_run),
    }
    result = compute(items, rows, r4)
    result["stage_latency_ms"] = stage_latency(rows)
    run_dir.mkdir(parents=True, exist_ok=True)
    (run_dir / "config.json").write_text(json.dumps(config, ensure_ascii=False, indent=1), "utf-8")
    (run_dir / "rankings.jsonl").write_text(
        "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows.values()), "utf-8"
    )
    (run_dir / "metrics.json").write_text(json.dumps(result, ensure_ascii=False, indent=1), "utf-8")
    md = to_markdown(result, config)
    (run_dir / "report.md").write_text(md, "utf-8")
    print(md)
    return 0


if __name__ == "__main__":
    sys.exit(main())
