"""Timing audit of the question-by-question reviews (quiz_web modes A, B and C).

For each mode: the number of choices, how they are spread over the options, the median
time per choice, and how often the reviewer chose differently from the assistant's
proposal. Times come from the "at" stamp of each saved answer (one-second resolution).

Rule for mode A (points of qa_v2), fixed in this module:

    an item counts as clicked through, not reviewed, if its time per point decision is
    under MIN_SECONDS_PER_POINT and none of its choices differs from the assistant's
    proposal.

The time of an item runs from the previous saved answer (of any item: the reviewer
reads the item before the first click) to the item's last answer, capped at
MAX_LEAD_SECONDS for the reading part (a longer gap is a break; the very first item of
the log, whose reading time is unknown, counts as after a break). An item flagged this
way keeps its lists but is not counted as human-verified: `--apply` adds a "demote"
entry to its review log (points_review.demote), so points_verified_by becomes
"assistant" again, and copies the changed qa_v2 lines into qa_v3.jsonl (whose first
lines are the qa_v2 items, byte for byte).

    python -m app.evaluation.quiz_audit [--run-id ID] [--apply]

Writes eval/datasets/quiz_audit.md.
"""

from __future__ import annotations

import argparse
import datetime as dt
import itertools
import json
import statistics
import sys
from collections import Counter
from pathlib import Path

MIN_SECONDS_PER_POINT = 5.0
MAX_LEAD_SECONDS = 600.0
REASON = (
    "quiz_audit: {spp:.1f} s per point decision (under {min:.0f} s, faster than the "
    "points can be read) and every choice equal to the assistant's proposal"
)


def _ts(s: str) -> dt.datetime:
    return dt.datetime.fromisoformat(s)


def _gaps(entries: list[dict]) -> list[float]:
    return [(_ts(b["at"]) - _ts(a["at"])).total_seconds() for a, b in itertools.pairwise(entries)]


def _median(xs: list[float]) -> float | None:
    return statistics.median(xs) if xs else None


def _summary(entries: list[dict], key) -> dict:
    entries = sorted(entries, key=lambda e: (e["at"], e.get("seq", 0)))
    gaps = _gaps(entries)
    within = [g for g in gaps if g <= MAX_LEAD_SECONDS]
    return {
        "n": len(entries),
        "first": entries[0]["at"] if entries else None,
        "last": entries[-1]["at"] if entries else None,
        "options": dict(Counter(key(e) for e in entries).most_common()),
        "median_gap_s": _median(within),
        "gaps_under_3s": sum(g < 3 for g in gaps),
        "breaks": sum(g > MAX_LEAD_SECONDS for g in gaps),
    }


# ----- mode A -------------------------------------------------------------------------
def mode_a(review_items: dict[str, dict]) -> dict:
    """`review_items`: the "items" of qa_v2.review.json."""
    log = []
    for item_id, m in review_items.items():
        for e in (m.get("points_review") or {}).get("log", []):
            log.append({**e, "item": item_id})
    log.sort(key=lambda e: (e["at"], e["seq"]))
    points = [e for e in log if e["kind"] == "point"]
    rows: dict[str, dict] = {}
    prev_at = None
    for e in log:
        if e["kind"] == "demote":
            continue
        r = rows.get(e["item"])
        if r is None:
            # the first item of the log: reading time unknown, counted like a break
            lead = (
                MAX_LEAD_SECONDS
                if prev_at is None
                else (_ts(e["at"]) - _ts(prev_at)).total_seconds()
            )
            r = rows[e["item"]] = {
                "lead_s": min(lead, MAX_LEAD_SECONDS),
                "first": e["at"],
                "last": e["at"],
                "points": 0,
                "differs": 0,
            }
        r["last"] = e["at"]
        if e["kind"] == "point":
            r["points"] += 1
            r["differs"] += e["choice"] != e["ai"]
        prev_at = e["at"]
    for item_id, r in rows.items():
        r["seconds"] = r["lead_s"] + (_ts(r["last"]) - _ts(r["first"])).total_seconds()
        r["s_per_point"] = r["seconds"] / max(r["points"], 1)
        r["flagged"] = r["points"] > 0 and r["s_per_point"] < MIN_SECONDS_PER_POINT
        r["flagged"] = r["flagged"] and r["differs"] == 0
        r["demoted"] = any(
            e["kind"] == "demote" for e in review_items[item_id]["points_review"]["log"]
        )
    out = _summary(points, lambda e: e["choice"])
    out.update(
        {
            "ai_proposal": dict(Counter(e["ai"] for e in points).most_common()),
            "choice_differs_from_ai": sum(e["choice"] != e["ai"] for e in points),
            "final_differs_from_ai": sum(e["final"] != e["ai"] for e in points),
            "median_s_per_point": _median([r["s_per_point"] for r in rows.values()]),
            "items": rows,
            "flagged": sorted(i for i, r in rows.items() if r["flagged"]),
        }
    )
    return out


# ----- mode B -------------------------------------------------------------------------
def mode_b(quiz: dict) -> dict:
    """`quiz`: the whole quiz_grades.json of a run."""
    answers = [{**a, "item": i} for i, m in quiz["items"].items() for a in m["answers"]]
    out = _summary(answers, lambda e: f"{e['step']}:{e['value']}")
    out["invalid"] = quiz.get("invalid")
    return out


# ----- mode C -------------------------------------------------------------------------
def mode_c(review_items: dict[str, dict]) -> dict:
    """`review_items`: the "items" of qa_v3.review.json. The assistant drafted every
    question as one the Code cannot answer, so its proposal is "no"."""
    log = [
        {**e, "item": i}
        for i, m in review_items.items()
        for e in (m.get("near_review") or {}).get("log", [])
    ]
    out = _summary(log, lambda e: e["value"])
    out["choice_differs_from_ai"] = sum(e["value"] != "no" for e in log)
    return out


# ----- report -------------------------------------------------------------------------
def _s(x: float | None) -> str:
    return "n/a" if x is None else f"{x:.1f}"


def to_markdown(a: dict, b: dict | None, c: dict, b_run: str | None) -> str:
    lines = [
        "# Timing audit of the quiz reviews",
        "",
        "Produced by `python -m app.evaluation.quiz_audit` from `qa_v2.review.json` (mode A), "
        f"`qa_v3.review.json` (mode C){f' and run {b_run} (mode B)' if b else ''}. Times "
        "are the saved-answer stamps (1 s resolution); gaps over "
        f"{MAX_LEAD_SECONDS:.0f} s are breaks and left out of the medians.",
        "",
        "| mode | choices | options | median s between choices | gaps < 3 s | differs from AI |",
        "|---|---|---|---|---|---|",
        f"| A (points) | {a['n']} | {a['options']} | {_s(a['median_gap_s'])} | "
        f"{a['gaps_under_3s']} | {a['choice_differs_from_ai']} chosen, "
        f"{a['final_differs_from_ai']} kept |",
    ]
    if b:
        lines.append(
            f"| B ({b_run}) | {b['n']} | {b['options']} | {_s(b['median_gap_s'])} | "
            f"{b['gaps_under_3s']} | n/a (blind) |"
        )
    lines += [
        f"| C (near_scope) | {c['n']} | {c['options']} | {_s(c['median_gap_s'])} | "
        f"{c['gaps_under_3s']} | {c['choice_differs_from_ai']} |",
        "",
        f"Mode A: the assistant proposed {a['ai_proposal']}. Median time per point decision, "
        f"reading included: {_s(a['median_s_per_point'])} s.",
        "",
    ]
    if b and b.get("invalid"):
        lines += [f"Mode B grades of {b_run} are marked invalid: {b['invalid']['reason']}", ""]
    lines += [
        "## Mode A rule",
        "",
        f"An item is clicked through if its time per point decision is under "
        f"{MIN_SECONDS_PER_POINT:.0f} s (reading time before the first click included, "
        f"capped at {MAX_LEAD_SECONDS:.0f} s) and none of its choices differs from the "
        "assistant's proposal. Such an item keeps its lists, but points_verified_by goes "
        'back to "assistant".',
        "",
        f"Flagged: {len(a['flagged'])} of {len(a['items'])} items.",
        "",
        "| item | points | seconds | s per point | differs | flagged | demoted |",
        "|---|---|---|---|---|---|---|",
    ]
    for item_id, r in sorted(a["items"].items(), key=lambda kv: kv[1]["s_per_point"]):
        lines.append(
            f"| {item_id} | {r['points']} | {r['seconds']:.0f} | {r['s_per_point']:.1f} | "
            f"{r['differs']} | {'yes' if r['flagged'] else ''} | "
            f"{'yes' if r['demoted'] else ''} |"
        )
    return "\n".join(lines) + "\n"


REOPEN_REASON = (
    "reopened for a new review: the answers of this review came faster than the points "
    "can be read and none differed from the assistant's proposal (see quiz_audit.md)"
)


def sync_v3(v2_path: Path, v3_path: Path) -> list[str]:
    """Copies the qa_v2 lines into qa_v3.jsonl where the same id differs; returns the ids."""
    from app.evaluation import dataset as ds

    return ds.sync_lines(v2_path, v3_path)


def main(argv: list[str] | None = None) -> int:
    from app.config import get_settings

    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--run-id", help="also audit the mode B grades of this run")
    ap.add_argument("--apply", action="store_true", help="demote the flagged mode A items")
    ap.add_argument(
        "--reopen",
        action="store_true",
        help="start the review of the flagged (demoted) items again in qa_v3; the old "
        "answers stay in the review history",
    )
    args = ap.parse_args(argv)
    s = get_settings()
    dsets = Path(s.eval_dir) / "datasets"
    v2, v3 = dsets / "qa_v2.jsonl", dsets / "qa_v3.jsonl"

    def review(path: Path) -> dict:
        return json.loads(path.with_suffix(".review.json").read_text("utf-8"))["items"]

    a = mode_a(review(v2))
    if args.apply:
        todo = [i for i in a["flagged"] if not a["items"][i]["demoted"]]
        if todo:
            from app.evaluation import points_review as pr
            from app.evaluation.review_store import ReviewStore
            from app.law.chunks import build_chunks
            from app.law.loader import load_law

            loaded = load_law(s.law_raw_dir)
            store = ReviewStore(v2, build_chunks(loaded.law, loaded.meta))
            for i in todo:
                r = a["items"][i]
                reason = REASON.format(spp=r["s_per_point"], min=MIN_SECONDS_PER_POINT)
                pr.demote(store, i, reason)
            print(f"demoted {len(todo)} items: {', '.join(todo)}")
        changed = sync_v3(v2, v3) if v3.exists() else []
        print(f"qa_v3.jsonl: {len(changed)} lines copied from qa_v2")
        a = mode_a(review(v2))
    if args.reopen:
        from app.evaluation import points_review as pr
        from app.evaluation.review_store import ReviewStore
        from app.law.chunks import build_chunks
        from app.law.loader import load_law

        loaded = load_law(s.law_raw_dir)
        chunks = build_chunks(loaded.law, loaded.meta)
        src, dst = ReviewStore(v2, chunks), ReviewStore(v3, chunks)
        todo = [
            i
            for i in a["flagged"]
            if a["items"][i]["demoted"] and not (pr.review_of(src, i) or {}).get("moved_to")
        ]
        for i in todo:
            pr.reopen_from(src, dst, i, REOPEN_REASON)
        print(f"reopened in qa_v3: {len(todo)} items: {', '.join(todo)}")
    b = None
    if args.run_id:
        p = Path(s.eval_dir) / "runs" / args.run_id / "human" / "quiz_grades.json"
        b = mode_b(json.loads(p.read_text("utf-8")))
    c = mode_c(review(v3)) if v3.exists() else mode_c({})
    md = to_markdown(a, b, c, args.run_id)
    moved = sorted(i for i, m in review(v2).items() if m.get("points_review", {}).get("moved_to"))
    if moved:
        md += (
            f"\nReopened: the review of {len(moved)} flagged items ({', '.join(moved)}) was "
            "started again in qa_v3 (`quiz_audit --reopen`); their earlier answers stay in "
            "`qa_v2.review.json` and in the review history in `qa_v3.review.json`.\n"
        )
    (dsets / "quiz_audit.md").write_text(md, encoding="utf-8", newline="\n")
    print(md)
    return 0


if __name__ == "__main__":
    sys.exit(main())
