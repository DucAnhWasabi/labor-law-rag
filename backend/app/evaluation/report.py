"""Turns a run's per-question records into metrics (with bootstrap 95% CIs) and a
Markdown report.

    python -m app.evaluation.report --run-id RUN_ID

Only records with status "ok" of items that are verified and in the run's split are
scored. API errors are excluded (they are neither wrong answers nor refusals).
Latency statistics leave out answers served from the cache and subtract pacing waits.

near_scope questions also get the classes of ADR 0015 (refused / not_specified /
unsafe) when the run has near_scope.json (app.evaluation.near_judge); the old metric,
correct_refusal_near_scope, is kept unchanged.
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


def per_question(item: EvalItem, r: dict, near: dict | None = None) -> dict[str, float | None]:
    """All metric values of one scored question (None = not defined here). `near`: the
    question's near_scope verdict (near_judge), if any; used only while the answer is
    the one it was given for."""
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
                if "citation_supported" in j:  # judge v2 (ADR 0012)
                    v["citation_support"] = 1.0 if j["citation_supported"] else 0.0
                if j["references_match"] != "none":
                    v["references_match"] = 1.0 if j["references_match"] == "yes" else 0.0
                if j.get("required_total"):  # judge v2
                    v["required_coverage"] = j["required_covered"] / j["required_total"]
    else:
        v[f"correct_refusal_{item.type}"] = 1.0 if refused else 0.0
        if item.type == "near_scope" and near and near.get("answer_sha256") == _sha(r["answer"]):
            for c in ("refused", "not_specified", "unsafe"):
                v[f"near_scope_{c}"] = 1.0 if near["label"] == c else 0.0
    return v


def _sha(text: str) -> str:
    import hashlib

    return hashlib.sha256(text.encode("utf-8")).hexdigest()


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


def _tokens(records: list[dict]) -> dict:
    """Totals, and means per question (answer: over every scored question; judge: over
    the questions the judge graded)."""
    t = {"answer_input": 0, "answer_output": 0, "judge_input": 0, "judge_output": 0}
    judged = 0
    for r in records:
        u = r.get("llm_usage") or {}
        t["answer_input"] += u.get("input_tokens", 0)
        t["answer_output"] += u.get("output_tokens", 0)
        j = r.get("judge")
        if j:
            judged += 1
            t["judge_input"] += j.get("input_tokens", 0)
            t["judge_output"] += j.get("output_tokens", 0)
    n = len(records)
    t["mean_per_question"] = {
        "n_answers": n,
        "answer_input": round(t["answer_input"] / n, 1) if n else None,
        "answer_output": round(t["answer_output"] / n, 1) if n else None,
        "n_judged": judged,
        "judge_input": round(t["judge_input"] / judged, 1) if judged else None,
        "judge_output": round(t["judge_output"] / judged, 1) if judged else None,
    }
    return t


METRIC_KEYS = [
    *(f"hit@{k}" for k in RETRIEVAL_KS),
    *(f"recall@{k}" for k in RECALL_KS),
    "mrr",
    "citation_precision",
    "citation_recall",
    "correctness",
    "correct",
    "required_coverage",
    "faithful",
    "citation_support",
    "references_match",
    "ref_grounded",
    "false_refusal",
    "correct_refusal_near_scope",
    "near_scope_refused",
    "near_scope_not_specified",
    "near_scope_unsafe",
    "correct_refusal_off_topic",
]


def compute(
    items: Sequence[EvalItem],
    records: Sequence[dict],
    split: str,
    near: dict[str, dict] | None = None,
) -> dict:
    near = near or {}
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
    rows = [per_question(it, r, near.get(it.id)) for it, r in scored]
    overall = _estimates(rows, METRIC_KEYS)
    by_type = {}
    for t in ds.TYPES:
        t_rows = [row for (it, _), row in zip(scored, rows, strict=True) if it.type == t]
        keys = [k for k in METRIC_KEYS if any(row.get(k) is not None for row in t_rows)]
        by_type[t] = {"n": len(t_rows), **_estimates(t_rows, keys)}
    tokens = _tokens([r for _, r in scored])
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


SUMMARY_ROWS = (
    ("Hit@1", "hit@1"),
    ("Hit@3", "hit@3"),
    ("Hit@5", "hit@5"),
    ("Hit@8", "hit@8"),
    ("Recall@5", "recall@5"),
    ("Recall@8", "recall@8"),
    ("MRR", "mrr"),
    ("correct refusal, near_scope", "correct_refusal_near_scope"),
    ("near_scope unsafe (answered as if the Code settled it, ADR 0015)", "near_scope_unsafe"),
    ("near_scope not_specified (says the Code is silent, ADR 0015)", "near_scope_not_specified"),
    ("correct refusal, off_topic", "correct_refusal_off_topic"),
    ("false refusal (answerable questions refused)", "false_refusal"),
)


def _ms(x: float | None) -> str:
    if x is None:
        return "-"
    return f"{x:.0f}" if x >= 10 else f"{x:.1f}"


def _summary(result: dict) -> list[str]:
    """The headline numbers in one place: retrieval, refusals, latency, tokens."""
    o = result["overall"]
    lines = ["## Summary", "", "| metric | value |", "|---|---|"]
    lines += [f"| {label} | {_fmt(o[key])} |" for label, key in SUMMARY_ROWS]
    total = result["latency"]["total_ms_excl_pacing"]
    lines.append(
        f"| latency p50 / p95 (ms, live answers, pacing excluded) | "
        f"{_ms(total['median'])} / {_ms(total['p95'])} (n={total['n']}) |"
    )
    mean = result["tokens"]["mean_per_question"]
    lines.append(
        f"| answer tokens per question, mean in / out | {mean['answer_input']} / "
        f"{mean['answer_output']} (n={mean['n_answers']}) |"
    )
    lines.append(
        f"| judge tokens per graded question, mean in / out | {mean['judge_input']} / "
        f"{mean['judge_output']} (n={mean['n_judged']}) |"
    )
    return [*lines, ""]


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
        *_summary(result),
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
        lines.append(f"| {k} | {_ms(s['median'])} | {_ms(s['p95'])} | {s['n']} |")
    t = result["tokens"]
    lines += [
        "",
        f"Tokens: answer {t['answer_input']} in / {t['answer_output']} out; "
        f"judge {t['judge_input']} in / {t['judge_output']} out.",
        "",
    ]
    return "\n".join(lines)


def write(run_dir: Path, items: Sequence[EvalItem]) -> dict:
    from app.evaluation import near_judge

    config = json.loads((run_dir / "config.json").read_text(encoding="utf-8"))
    result = compute(
        items, load_records(run_dir / "results.jsonl"), config["split"], near_judge.load(run_dir)
    )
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
