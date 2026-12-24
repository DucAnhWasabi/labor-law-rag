"""Turns a run's per-question records into metrics (with bootstrap 95% CIs) and a
Markdown report.

    python -m app.evaluation.report --run-id RUN_ID

Only records with status "ok" of items that are verified and in the run's split are
scored. API errors are excluded (they are neither wrong answers nor refusals).
Latency statistics leave out answers served from the cache and subtract pacing waits.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Callable, Sequence
from pathlib import Path

from app.evaluation import dataset as ds
from app.evaluation import metrics as m
from app.evaluation.dataset import EvalItem

RETRIEVAL_KS = (1, 3, 5, 8)
RECALL_KS = (5, 8)


def last_records(records: Sequence[dict]) -> dict[str, dict]:
    """The latest record per item id (a resumed run appends retries)."""
    out: dict[str, dict] = {}
    for r in records:
        out[r["id"]] = r
    return out


def load_records(path: Path) -> list[dict]:
    if not Path(path).exists():
        return []
    lines = Path(path).read_text(encoding="utf-8").splitlines()
    return [json.loads(line) for line in lines if line.strip()]


def _ranked(r: dict) -> list[str]:
    return [h["chunk_id"] for h in sorted(r["retrieval"], key=lambda h: h["rank"])]


def per_question(item: EvalItem, r: dict) -> dict[str, float | None]:
    """All metric values of one scored question (None = not defined here)."""
    v: dict[str, float | None] = {}
    refused = bool(r["refused"])
    if item.answerable:
        ranked, gold = _ranked(r), item.gold_chunks
        for k in RETRIEVAL_KS:
            v[f"hit@{k}"] = m.hit_at_k(ranked, gold, k)
        for k in RECALL_KS:
            v[f"recall@{k}"] = m.recall_at_k(ranked, gold, k)
        v["mrr"] = m.reciprocal_rank(ranked, gold)
        v["citation_precision"] = m.citation_precision(r["citations"], gold, item.acceptable_chunks)
        v["citation_recall"] = m.citation_recall(r["citations"], gold)
        v["false_refusal"] = 1.0 if refused else 0.0
        if not refused:
            v["ref_grounded"] = m.ref_grounded_rate(r["answer"], r["citations"])
            j = r.get("judge")
            if j:
                v["correctness"] = m.CORRECTNESS_SCORE[j["correctness"]]
                v["correct"] = 1.0 if j["correctness"] == "correct" else 0.0
                v["faithful"] = 1.0 if j["faithful"] else 0.0
                if j["references_match"] != "none":
                    v["references_match"] = 1.0 if j["references_match"] == "yes" else 0.0
    else:
        v[f"correct_refusal_{item.type}"] = 1.0 if refused else 0.0
    return v


def _estimates(rows: list[dict[str, float | None]], keys: list[str]) -> dict[str, dict]:
    return {k: m.bootstrap_ci([row.get(k) for row in rows]).as_dict() for k in keys}


def _latency(records: list[dict]) -> dict:
    live = [r for r in records if not (r.get("llm_usage") or {}).get("cached")]
    lat = [r["latency_ms"] for r in live]

    def stats(f: Callable[[dict], float]) -> dict:
        xs = [f(x) for x in lat]
        return {"median": m.percentile(xs, 50), "p95": m.percentile(xs, 95), "n": len(xs)}

    return {
        "excluded_cached": len(records) - len(live),
        "total_ms_excl_pacing": stats(lambda x: x["total_ms"] - x.get("pacing_wait_ms", 0.0)),
        "llm_ms": stats(lambda x: x["llm_ms"]),
        "embed_ms": stats(lambda x: x["embed_ms"]),
        "retrieve_ms": stats(lambda x: x["retrieve_ms"]),
        "pacing_wait_ms_sum": sum(x.get("pacing_wait_ms", 0.0) for x in lat),
    }


METRIC_KEYS = [
    *(f"hit@{k}" for k in RETRIEVAL_KS),
    *(f"recall@{k}" for k in RECALL_KS),
    "mrr",
    "citation_precision",
    "citation_recall",
    "correctness",
    "correct",
    "faithful",
    "references_match",
    "ref_grounded",
    "false_refusal",
    "correct_refusal_near_scope",
    "correct_refusal_off_topic",
]


def compute(items: Sequence[EvalItem], records: Sequence[dict], split: str) -> dict:
    by_id = {i.id: i for i in items}
    latest = last_records(records)
    in_scope = [i for i in items if i.verified and i.split == split]
    scored: list[tuple[EvalItem, dict]] = []
    errors, pending = [], []
    for it in in_scope:
        r = latest.get(it.id)
        if r is None:
            pending.append(it.id)
        elif r["status"] != "ok":
            errors.append(it.id)
        else:
            scored.append((it, r))
    rows = [per_question(it, r) for it, r in scored]
    overall = _estimates(rows, METRIC_KEYS)
    by_type = {}
    for t in ds.TYPES:
        t_rows = [row for (it, _), row in zip(scored, rows, strict=True) if it.type == t]
        keys = [k for k in METRIC_KEYS if any(row.get(k) is not None for row in t_rows)]
        by_type[t] = {"n": len(t_rows), **_estimates(t_rows, keys)}
    tokens = {"answer_input": 0, "answer_output": 0, "judge_input": 0, "judge_output": 0}
    for _, r in scored:
        u = r.get("llm_usage") or {}
        tokens["answer_input"] += u.get("input_tokens", 0)
        tokens["answer_output"] += u.get("output_tokens", 0)
        j = r.get("judge") or {}
        tokens["judge_input"] += j.get("input_tokens", 0)
        tokens["judge_output"] += j.get("output_tokens", 0)
    unknown = sorted(set(latest) - set(by_id))
    return {
        "split": split,
        "counts": {
            "verified_in_split": len(in_scope),
            "scored": len(scored),
            "errors_excluded": errors,
            "pending": pending,
            "records_for_unknown_ids": unknown,
        },
        "overall": overall,
        "by_type": by_type,
        "latency": _latency([r for _, r in scored]),
        "tokens": tokens,
        "per_question": {it.id: row for (it, _), row in zip(scored, rows, strict=True)},
    }


def _fmt(e: dict) -> str:
    if e.get("mean") is None:
        return "-"
    lo, hi = e["ci95"]
    return f"{e['mean']:.3f} [{lo:.3f}, {hi:.3f}] (n={e['n']})"


def to_markdown(result: dict, config: dict) -> str:
    c = result["counts"]
    lines = [
        f"# Eval run {config.get('run_id', '?')}",
        "",
        f"- split: {result['split']}; dataset: {config.get('dataset')} "
        f"(sha256 {str(config.get('dataset_sha256', ''))[:12]})",
        f"- git commit: {config.get('git_commit')}; as_of: {config.get('as_of')}",
        f"- answer model: {config.get('settings', {}).get('llm_model')}; "
        f"judge: {config.get('settings', {}).get('judge_model')}",
        f"- scored {c['scored']} of {c['verified_in_split']} verified questions; "
        f"API errors excluded: {len(c['errors_excluded'])}; pending: {len(c['pending'])}",
        "",
        "Mean [bootstrap 95% CI] (n = questions where the metric is defined).",
        "",
        "## Overall",
        "",
        "| metric | value |",
        "|---|---|",
    ]
    lines += [f"| {k} | {_fmt(v)} |" for k, v in result["overall"].items()]
    lines += ["", "## By type", ""]
    for t, block in result["by_type"].items():
        lines += [f"### {t} (n={block['n']})", "", "| metric | value |", "|---|---|"]
        lines += [f"| {k} | {_fmt(v)} |" for k, v in block.items() if k != "n"]
        lines.append("")
    lat = result["latency"]
    lines += [
        "## Latency (live answers only; pacing waits subtracted)",
        "",
        f"Cached answers excluded: {lat['excluded_cached']}. "
        f"Total pacing wait: {lat['pacing_wait_ms_sum']:.0f} ms.",
        "",
        "| stage | median ms | p95 ms | n |",
        "|---|---|---|---|",
    ]
    for k in ("total_ms_excl_pacing", "llm_ms", "embed_ms", "retrieve_ms"):
        s = lat[k]
        lines.append(f"| {k} | {s['median']} | {s['p95']} | {s['n']} |")
    t = result["tokens"]
    lines += [
        "",
        f"Tokens: answer {t['answer_input']} in / {t['answer_output']} out; "
        f"judge {t['judge_input']} in / {t['judge_output']} out.",
        "",
    ]
    return "\n".join(lines)


def write(run_dir: Path, items: Sequence[EvalItem]) -> dict:
    config = json.loads((run_dir / "config.json").read_text(encoding="utf-8"))
    result = compute(items, load_records(run_dir / "results.jsonl"), config["split"])
    (run_dir / "metrics.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8"
    )
    (run_dir / "report.md").write_text(to_markdown(result, config), encoding="utf-8")
    return result


def main(argv: list[str] | None = None) -> int:
    from app.config import get_settings

    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--run-id", required=True)
    ap.add_argument("--dataset", type=Path)
    args = ap.parse_args(argv)
    s = get_settings()
    run_dir = Path(s.eval_dir) / "runs" / args.run_id
    config = json.loads((run_dir / "config.json").read_text(encoding="utf-8"))
    path = args.dataset or Path(s.eval_dir) / config["dataset"]
    write(run_dir, ds.load(path))
    print((run_dir / "report.md").read_text(encoding="utf-8"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
