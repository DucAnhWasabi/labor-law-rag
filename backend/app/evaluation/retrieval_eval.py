"""Retrieval experiment (stage 3C, ADR 0013): R0 dense, R1 BM25, R2 hybrid (RRF),
R3 hybrid + reranker, on the same questions. No LLM is called.

    python -m app.evaluation.retrieval_eval --split dev [--run-id ID] [--dataset PATH]

    R0  bge-m3 dense, exact cosine (pgvector): the baseline retrieval
    R1  BM25 over Vietnamese word segmentation (app/rag/lexical.py)
    R2  RRF (k=60) of the R0 and R1 rankings, each cut at depth 50
    R3  R2, then the top 30 reranked by bge-reranker-v2-m3

Each config keeps its top 8 (RETRIEVAL_TOP_K), as the context the model would see.
Metrics are computed on those 8 for the answerable verified items of the split:
Hit@1/3/5/8, Recall@5/8, MRR, each with a bootstrap 95% CI.

Pairwise comparisons (R1, R2, R3 against R0, and R3 against R2) use the same
questions: the mean per-question difference with a paired bootstrap 95% CI, and the
questions that go from a miss to a hit and from a hit to a miss (Hit@8 and Hit@1).

Latency: per question and per stage (embedding, dense search, BM25, fusion,
reranking), p50 / p95; a config's latency is the sum of its stages. RAM: resident
memory (Linux /proc) after each component is loaded, and the peak.

The best config is chosen by a rule fixed before the run: highest Recall@8, then
MRR, then lower p50 latency.

Output: eval/runs/<run_id>/ config.json, rankings.jsonl, metrics.json, report.md.
The test split is refused unless --allow-test is given.
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import random
import sys
import time
from collections.abc import Callable, Sequence
from pathlib import Path

from app.evaluation import dataset as ds
from app.evaluation import metrics as m
from app.evaluation import report
from app.evaluation.dataset import EvalItem

CONFIGS = ("R0", "R1", "R2", "R3")
DESCRIPTIONS = {
    "R0": "dense bge-m3 (baseline)",
    "R1": "BM25, Vietnamese word segmentation (pyvi)",
    "R2": "hybrid: RRF(k=60) of R0 and R1, depth 50 each",
    "R3": "R2 + bge-reranker-v2-m3 on the top 30",
}
STAGES = {
    "R0": ("embed_ms", "dense_ms"),
    "R1": ("bm25_ms",),
    "R2": ("embed_ms", "dense_ms", "bm25_ms", "fuse_ms"),
    "R3": ("embed_ms", "dense_ms", "bm25_ms", "fuse_ms", "rerank_ms"),
}
PAIRS = (("R1", "R0"), ("R2", "R0"), ("R3", "R0"), ("R3", "R2"))
METRICS = ("hit@1", "hit@3", "hit@5", "hit@8", "recall@5", "recall@8", "mrr")
FLIP_METRICS = ("hit@8", "hit@1")
DEPTH = 50  # each ranking fed to RRF
RERANK_POOL = 30
TOP_K = 8
N_BOOT = 10_000
SEED = 20261224


# ----- metrics ------------------------------------------------------------------------
def per_question(ranked: Sequence[str], gold: Sequence[str]) -> dict[str, float]:
    top = list(ranked[:TOP_K])
    return {
        "hit@1": m.hit_at_k(top, gold, 1),
        "hit@3": m.hit_at_k(top, gold, 3),
        "hit@5": m.hit_at_k(top, gold, 5),
        "hit@8": m.hit_at_k(top, gold, 8),
        "recall@5": m.recall_at_k(top, gold, 5),
        "recall@8": m.recall_at_k(top, gold, 8),
        "mrr": m.reciprocal_rank(top, gold),
    }


def paired_diff(a: Sequence[float], b: Sequence[float], *, n_boot: int = N_BOOT) -> dict:
    """Mean of a - b over the same questions, with a paired percentile bootstrap CI."""
    d = [x - y for x, y in zip(a, b, strict=True)]
    n = len(d)
    if n == 0:
        return {"mean": None, "ci95": [None, None], "n": 0}
    rng = random.Random(SEED)
    means = sorted(sum(rng.choices(d, k=n)) / n for _ in range(n_boot))
    lo, hi = means[int(0.025 * n_boot)], means[min(n_boot - 1, int(0.975 * n_boot))]
    return {"mean": sum(d) / n, "ci95": [lo, hi], "n": n}


def flips(ids: Sequence[str], new: Sequence[float], old: Sequence[float]) -> dict:
    return {
        "miss_to_hit": [i for i, x, y in zip(ids, new, old, strict=True) if x > y],
        "hit_to_miss": [i for i, x, y in zip(ids, new, old, strict=True) if x < y],
    }


def best_config(summary: dict[str, dict]) -> str:
    """Rule fixed before the run: Recall@8, then MRR, then lower p50 latency."""
    return max(
        summary,
        key=lambda c: (
            summary[c]["recall@8"]["mean"],
            summary[c]["mrr"]["mean"],
            -(summary[c]["latency_ms"]["p50"] or 0.0),
        ),
    )


def compute(items: Sequence[EvalItem], rows: dict[str, dict]) -> dict:
    """`rows`: item id -> {"rankings": {config: [chunk ids]}, "timing": {stage: ms}}."""
    scored = [i for i in items if i.answerable and i.id in rows]
    ids = [i.id for i in scored]
    values = {
        c: [per_question(rows[i.id]["rankings"][c], i.gold_chunks) for i in scored] for c in CONFIGS
    }
    summary: dict[str, dict] = {}
    for c in CONFIGS:
        s = {k: m.bootstrap_ci([v[k] for v in values[c]]).as_dict() for k in METRICS}
        lat = [sum(rows[i]["timing"][st] for st in STAGES[c]) for i in ids]
        s["latency_ms"] = {
            "p50": m.percentile(lat, 50),
            "p95": m.percentile(lat, 95),
            "n": len(lat),
        }
        summary[c] = s
    pairs = {}
    for new, old in PAIRS:
        pairs[f"{new}-{old}"] = {
            "diff": {
                k: paired_diff([v[k] for v in values[new]], [v[k] for v in values[old]])
                for k in METRICS
            },
            "flips": {
                k: flips(ids, [v[k] for v in values[new]], [v[k] for v in values[old]])
                for k in FLIP_METRICS
            },
        }
    return {
        "n_questions": len(ids),
        "summary": summary,
        "pairs": pairs,
        "best": best_config(summary),
        "per_question": {i: {c: values[c][n] for c in CONFIGS} for n, i in enumerate(ids)},
    }


# ----- report -------------------------------------------------------------------------
def _ci(e: dict, digits: int = 3) -> str:
    if e["mean"] is None:
        return "-"
    lo, hi = e["ci95"]
    return f"{e['mean']:.{digits}f} [{lo:.{digits}f}, {hi:.{digits}f}]"


def _diff(e: dict) -> str:
    if e["mean"] is None:
        return "-"
    lo, hi = e["ci95"]
    return f"{e['mean']:+.3f} [{lo:+.3f}, {hi:+.3f}]"


def _mb(x: float | None) -> str:
    return "n/a" if x is None else f"{x:.0f}"


def to_markdown(result: dict, config: dict) -> str:
    s = result["summary"]
    lines = [
        f"# Retrieval experiment {config['run_id']}",
        "",
        f"- produced by `python -m app.evaluation.retrieval_eval --split {config['split']}` "
        f"(dataset {config['dataset']}, sha256 {config['dataset_sha256'][:12]})",
        f"- git commit: {config['git_commit']}; dirty: {config['git_dirty']}",
        f"- {result['n_questions']} answerable verified {config['split']} questions; "
        f"top {TOP_K} kept per config; no LLM call",
        f"- embedding {config['embedding']}; reranker {config['reranker']}",
        "",
        "Mean [bootstrap 95% CI].",
        "",
        "## Configs",
        "",
        "| config | " + " | ".join(METRICS) + " | latency p50 / p95 ms |",
        "|---" * (len(METRICS) + 2) + "|",
    ]
    for c in CONFIGS:
        lat = s[c]["latency_ms"]
        lines.append(
            f"| {c} | "
            + " | ".join(_ci(s[c][k]) for k in METRICS)
            + f" | {lat['p50']:.0f} / {lat['p95']:.0f} |"
        )
    lines += ["", *(f"- {c}: {DESCRIPTIONS[c]}" for c in CONFIGS), ""]
    lines += [
        f"**Best by the fixed rule** (Recall@8, then MRR, then p50 latency): **{result['best']}**.",
        "",
        "## Pairwise (same questions): mean difference [paired bootstrap 95% CI]",
        "",
        "| pair | " + " | ".join(METRICS) + " |",
        "|---" * (len(METRICS) + 1) + "|",
    ]
    for pair, p in result["pairs"].items():
        lines.append(f"| {pair} | " + " | ".join(_diff(p["diff"][k]) for k in METRICS) + " |")
    lines += ["", "## Questions that change", ""]
    for pair, p in result["pairs"].items():
        for k in FLIP_METRICS:
            f = p["flips"][k]
            up = ", ".join(f["miss_to_hit"]) or "none"
            down = ", ".join(f["hit_to_miss"]) or "none"
            lines.append(f"- {pair}, {k}: miss → hit: {up}; hit → miss: {down}")
    ram = config["ram_mb"]
    lines += [
        "",
        "## Latency per stage (ms, per question)",
        "",
        "| stage | p50 | p95 |",
        "|---|---|---|",
    ]
    for st, v in result["stage_latency_ms"].items():
        lines.append(f"| {st} | {v['p50']:.1f} | {v['p95']:.1f} |")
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
    ]
    return "\n".join(lines)


# ----- running ------------------------------------------------------------------------
def rss_mb() -> tuple[float | None, float | None]:
    """(VmRSS, VmHWM) in MB from /proc (Linux); (None, None) elsewhere."""
    try:
        text = Path("/proc/self/status").read_text()
    except OSError:
        return None, None
    vals = {}
    for line in text.splitlines():
        key, _, rest = line.partition(":")
        if key in ("VmRSS", "VmHWM"):
            vals[key] = int(rest.split()[0]) / 1024
    return vals.get("VmRSS"), vals.get("VmHWM")


def _ms(t0: float) -> float:
    return (time.perf_counter() - t0) * 1000


def rank_one(
    question: str,
    *,
    embed: Callable[[str], list[float]],
    dense: Callable[[list[float], int], list[str]],
    lexical: Callable[[str, int], list[str]],
    rerank: Callable[[str, list[str]], list[str]],
) -> tuple[dict[str, list[str]], dict[str, float]]:
    """The four rankings of one question, and the time of each stage."""
    from app.rag.hybrid import rrf

    t: dict[str, float] = {}
    t0 = time.perf_counter()
    vector = embed(question)
    t["embed_ms"] = _ms(t0)
    t0 = time.perf_counter()
    r0 = dense(vector, DEPTH)
    t["dense_ms"] = _ms(t0)
    t0 = time.perf_counter()
    r1 = lexical(question, DEPTH)
    t["bm25_ms"] = _ms(t0)
    t0 = time.perf_counter()
    r2 = [d for d, _ in rrf([r0, r1])]
    t["fuse_ms"] = _ms(t0)
    t0 = time.perf_counter()
    r3 = rerank(question, r2[:RERANK_POOL]) + r2[RERANK_POOL:]
    t["rerank_ms"] = _ms(t0)
    cut = {"R0": r0, "R1": r1, "R2": r2, "R3": r3}
    return {c: r[:TOP_K] for c, r in cut.items()}, t


def stage_latency(rows: dict[str, dict]) -> dict:
    stages = ("embed_ms", "dense_ms", "bm25_ms", "fuse_ms", "rerank_ms")
    return {
        st: {
            "p50": m.percentile([r["timing"][st] for r in rows.values()], 50),
            "p95": m.percentile([r["timing"][st] for r in rows.values()], 95),
        }
        for st in stages
    }


def r0_check(rows: dict[str, dict], baseline: Path) -> str:
    """Compares R0 with the top 8 recorded by the baseline answer run (same index)."""
    path = baseline / "results.jsonl"
    if not path.exists():
        return f"no baseline run at {baseline.name}"
    recs = report.last_records(report.load_records(path))
    same = diff = 0
    for i, row in rows.items():
        r = recs.get(i)
        if r is None or r.get("status") != "ok":
            continue
        old = [h["chunk_id"] for h in sorted(r["retrieval"], key=lambda h: h["rank"])]
        if old == row["rankings"]["R0"]:
            same += 1
        else:
            diff += 1
    return (
        f"R0 top {TOP_K} equals the ranking recorded by run {baseline.name} for {same} "
        f"questions, differs for {diff}."
    )


def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--split", required=True, choices=ds.SPLITS)
    ap.add_argument("--run-id")
    ap.add_argument("--dataset", type=Path)
    ap.add_argument("--baseline-run", default="20261225-dev-baseline")
    ap.add_argument("--allow-test", action="store_true")
    args = ap.parse_args(argv)
    if args.split == "test" and not args.allow_test:
        print("Refusing to run the test split without --allow-test.")
        return 1

    from app.config import get_settings
    from app.db import get_engine
    from app.evaluation.run import git_commit
    from app.law.chunks import build_chunks
    from app.law.loader import load_law
    from app.providers import get_embedding_provider, get_reranker_provider
    from app.rag.lexical import LexicalRetriever, pyvi_tokenizer
    from app.rag.retrieval import PgVectorRetriever

    s = get_settings()
    eval_dir = Path(s.eval_dir)
    path = args.dataset or ds.default_path(eval_dir)
    items = [i for i in ds.load(path) if i.split == args.split and i.verified]
    run_id = args.run_id or f"{dt.datetime.now().strftime('%Y%m%d-%H%M')}-retrieval-{args.split}"
    run_dir = eval_dir / "runs" / run_id
    if (run_dir / "config.json").exists():
        print(f"{run_dir} exists; pick another --run-id")
        return 1

    ram: dict[str, float | None] = {"start": rss_mb()[0]}
    load_s: dict[str, float] = {}
    t0 = time.perf_counter()
    loaded = load_law(s.law_raw_dir)
    chunks = build_chunks(loaded.law, loaded.meta)
    ram["law chunks"] = rss_mb()[0]
    lexical = LexicalRetriever(chunks, pyvi_tokenizer())
    load_s["BM25 index"] = time.perf_counter() - t0
    ram["BM25 index (pyvi)"] = rss_mb()[0]
    t0 = time.perf_counter()
    embedder = get_embedding_provider(s)
    load_s["embedding model"] = time.perf_counter() - t0
    ram["embedding model"] = rss_mb()[0]
    retriever = PgVectorRetriever(get_engine(), embedder.identity)
    t0 = time.perf_counter()
    reranker = get_reranker_provider(s)
    load_s["reranker"] = time.perf_counter() - t0
    ram["reranker"] = rss_mb()[0]
    by_id = {c.chunk_id: c for c in chunks}

    def rerank(question: str, ids: list[str]) -> list[str]:
        res = reranker.rerank(question, [by_id[i].embed_text for i in ids])
        return [ids[r.index] for r in res]

    rows: dict[str, dict] = {}
    for n, item in enumerate(items, 1):
        rankings, timing = rank_one(
            item.question,
            embed=lambda q: embedder.embed([q])[0],
            dense=lambda v, k: [h.chunk.chunk_id for h in retriever.search(v, k)],
            lexical=lambda q, k: [c.chunk_id for c, _ in lexical.rank(q, k)],
            rerank=rerank,
        )
        rows[item.id] = {"id": item.id, "type": item.type, "rankings": rankings, "timing": timing}
        print(
            f"{n}/{len(items)} {item.id}: " + " ".join(f"{c}={r[:3]}" for c, r in rankings.items())
        )
    ram_info = {"steps": ram, "peak": rss_mb()[1]}

    commit, dirty = git_commit()
    try:
        rel = str(path.resolve().relative_to(eval_dir.resolve())).replace("\\", "/")
    except ValueError:
        rel = str(path)
    config = {
        "run_id": run_id,
        "created_at": dt.datetime.now(dt.UTC).isoformat(timespec="seconds"),
        "kind": "retrieval",
        "split": args.split,
        "dataset": rel,
        "dataset_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "git_commit": commit,
        "git_dirty": dirty,
        "embedding": embedder.identity.key,
        "reranker": f"{s.reranker_provider}:{s.reranker_model}@{s.reranker_model_revision}",
        "top_k": TOP_K,
        "rrf_depth": DEPTH,
        "rerank_pool": RERANK_POOL,
        "configs": DESCRIPTIONS,
        "ram_mb": ram_info,
        "load_s": load_s,
        "r0_check": r0_check(rows, eval_dir / "runs" / args.baseline_run),
    }
    result = compute(items, rows)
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
