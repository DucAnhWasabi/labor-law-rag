"""Agreement between the user's blind mode B grades (quiz_grades.json, format 2) and
judge v2 on one run's sample, at three levels:

- per required point: the user's đủ / thiếu / sai / không nhắc (covered / incomplete /
  wrong / missing) against the judge's covered / missing / wrong. The judge has no
  "incomplete": its prompt puts a point stated only in part under "missing", and the
  quiz computes the user's correctness the same way, so agreement counts incomplete =
  missing. The full 4 x 3 table is shown as well;
- per answer: correctness (correct / partial / incorrect) and faithful;
- near_scope: for answered items, the user's class (not_specified / unsafe / unsure)
  against the near_scope judge's (ADR 0015); refused items are "refused" by rule, and
  the user's view on the refusal is listed.

Every disagreement is printed verbatim: the question, the point, the sentence the user
clicked, the judge's note, the answer where needed.

    python -m app.evaluation.agreement_v2 --run-id ID [--dataset PATH]

Writes human/agreement_v2.json and human/agreement_v2.md in the run directory.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from app.evaluation import dataset as ds
from app.evaluation import human, near_judge, report
from app.evaluation import quiz_grade as qg

HUMAN_POINT = ("covered", "incomplete", "wrong", "missing")
JUDGE_POINT = ("covered", "missing", "wrong")
AS_JUDGE = {"covered": "covered", "incomplete": "missing", "wrong": "wrong", "missing": "missing"}
CORRECTNESS = ("incorrect", "partial", "correct")
NEAR = ("not_specified", "unsafe")


class AgreementError(Exception):
    pass


def _table(pairs, rows, cols) -> dict[str, dict[str, int]]:
    m = {r: dict.fromkeys(cols, 0) for r in rows}
    for a, b in pairs:
        m[a][b] += 1
    return m


def _stats(h: list, j: list, labels) -> dict:
    agree = sum(x == y for x, y in zip(h, j, strict=True))
    return {
        "n": len(h),
        "agree": agree,
        "percent": agree / len(h) if h else None,
        "kappa": human.cohen_kappa(h, j, labels),
    }


def compute(run_dir: Path, items: dict) -> dict:
    run_dir = Path(run_dir)
    grades = qg.QuizGrades(run_dir)
    if grades.invalid:
        raise AgreementError(f"grades marked invalid: {grades.invalid['reason']}")
    if grades.version != qg.VERSION:
        raise AgreementError(f"grades are format {grades.version}, not {qg.VERSION}")
    sample = human.load_sample(run_dir)
    records = report.last_records(report.load_records(run_dir / "results.jsonl"))
    near = near_judge.load(run_dir)
    points_rows, item_rows, near_rows, refused_rows, problems = [], [], [], [], []
    for item_id in sample["ids"]:
        g = grades.items.get(item_id, {}).get("result")
        if g is None:
            problems.append(f"{item_id}: not graded")
            continue
        rec, item = records[item_id], items[item_id]
        if g.get("refused"):
            refused_rows.append({"id": item_id, "type": item.type, "human": g["refusal_correct"]})
            continue
        if g.get("near_scope"):
            v = near.get(item_id)
            if v is None or v["answer_sha256"] != near_judge.sha(rec["answer"]):
                problems.append(f"{item_id}: no near_scope verdict for this answer")
                continue
            near_rows.append(
                {
                    "id": item_id,
                    "question": item.question,
                    "answer": rec["answer"],
                    "human": g["near_answer"],
                    "judge": v["label"],
                    "judge_explanation": v["explanation"],
                    "as_if_specified": v.get("as_if_specified", []),
                }
            )
            continue
        j = rec.get("judge")
        if not j:
            problems.append(f"{item_id}: no judge verdict")
            continue
        saved = grades.points(item_id)
        if saved is not None and saved != list(item.required_points):
            problems.append(f"{item_id}: graded against other points than the dataset's")
            continue
        if len(j["points"]) != len(g["points"]):
            problems.append(f"{item_id}: judge and human point counts differ")
            continue
        sents = qg.split_sentences(rec["answer"])
        for n, (hv, jp) in enumerate(zip(g["points"], j["points"], strict=True)):
            s = g["point_sentences"][n]
            chosen = s if isinstance(s, list) else ([] if s is None else [s])
            points_rows.append(
                {
                    "id": item_id,
                    "index": n + 1,
                    "question": item.question,
                    "point": item.required_points[n],
                    "human": hv,
                    "human_sentence": " ".join(sents[x] for x in chosen if x < len(sents)) or None,
                    "judge": jp["status"],
                    "judge_note": jp.get("note", ""),
                }
            )
        item_rows.append(
            {
                "id": item_id,
                "type": item.type,
                "question": item.question,
                "answer": rec["answer"],
                "human": g["correctness"],
                "judge": j["correctness"],
                "human_faithful": g["faithful"],
                "judge_faithful": j["faithful"],
                "human_extra": g["extra"],
                "human_extra_sentences": g["extra_sentences"],
                "judge_extra_claims": j.get("extra_claims", []),
                "judge_explanation": j.get("explanation", ""),
            }
        )
    hp = [AS_JUDGE[r["human"]] for r in points_rows]
    jp_ = [r["judge"] for r in points_rows]
    out = {
        "run_id": run_dir.name,
        "n_sample": len(sample["ids"]),
        "problems": problems,
        "points": {
            **_stats(hp, jp_, JUDGE_POINT),
            "table_human_x_judge": _table(
                [(r["human"], r["judge"]) for r in points_rows], HUMAN_POINT, JUDGE_POINT
            ),
            "rows": points_rows,
        },
    }
    hc = [r["human"] for r in item_rows]
    jc = [r["judge"] for r in item_rows]
    out["correctness"] = {
        **_stats(hc, jc, CORRECTNESS),
        "weighted_kappa": human.weighted_kappa(hc, jc, CORRECTNESS),
        "table_human_x_judge": _table(zip(hc, jc, strict=True), CORRECTNESS, CORRECTNESS),
        "rows": item_rows,
    }
    decided = [r for r in item_rows if r["human_faithful"] is not None]
    out["faithful"] = _stats(
        [r["human_faithful"] for r in decided],
        [r["judge_faithful"] for r in decided],
        (True, False),
    )
    nd = [r for r in near_rows if r["human"] in NEAR]
    out["near_scope"] = {
        **_stats([r["human"] for r in nd], [r["judge"] for r in nd], NEAR),
        "unsure": [r["id"] for r in near_rows if r["human"] not in NEAR],
        "table_human_x_judge": _table(
            [(r["human"], r["judge"]) for r in near_rows], (*NEAR, "unsure"), NEAR
        ),
        "rows": near_rows,
        "refused": refused_rows,
    }
    return out


def _pct(x) -> str:
    return "n/a" if x is None else f"{x:.0%}"


def _k(x) -> str:
    return "n/a" if x is None else f"{x:.2f}"


def _q(text: str) -> str:
    return "> " + "\n> ".join((text or "").splitlines() or [""])


def _matrix(m: dict, cols) -> list[str]:
    lines = ["| user \\ judge | " + " | ".join(cols) + " |", "|---" * (len(cols) + 1) + "|"]
    lines += [f"| {r} | " + " | ".join(str(v[c]) for c in cols) + " |" for r, v in m.items()]
    return lines


def to_markdown(a: dict) -> str:
    p, c, f, n = a["points"], a["correctness"], a["faithful"], a["near_scope"]
    lines = [
        f"# User vs judge v{a.get('judge_version', 2)}: {a['run_id']}",
        "",
        "Produced by `python -m app.evaluation.agreement_v2` from the user's blind mode B "
        "grades (`human/quiz_grades.json`), the judge verdicts in `results.jsonl` (newest "
        "record per item) and `near_scope.json`. A small sample: the percentages are "
        "counts, not estimates.",
        "",
        f"Sample: {a['n_sample']} items. Problems: {'; '.join(a['problems']) or 'none'}.",
        "",
        "| level | n | agree | % | kappa |",
        "|---|---|---|---|---|",
        f"| required point (incomplete = missing) | {p['n']} | {p['agree']} | "
        f"{_pct(p['percent'])} | {_k(p['kappa'])} |",
        f"| answer correctness | {c['n']} | {c['agree']} | {_pct(c['percent'])} | "
        f"{_k(c['kappa'])} (weighted {_k(c['weighted_kappa'])}) |",
        f"| faithful | {f['n']} | {f['agree']} | {_pct(f['percent'])} | {_k(f['kappa'])} |",
        f"| near_scope class (answered) | {n['n']} | {n['agree']} | {_pct(n['percent'])} | "
        f"{_k(n['kappa'])} |",
        "",
        "## Per point",
        "",
        *_matrix(p["table_human_x_judge"], JUDGE_POINT),
        "",
        "## Per answer (correctness)",
        "",
        *_matrix(c["table_human_x_judge"], CORRECTNESS),
        "",
        "## near_scope",
        "",
        *_matrix(n["table_human_x_judge"], NEAR),
        "",
    ]
    if n["refused"]:
        lines += [
            "Refused near_scope items (class refused by rule); the user's view on the refusal: "
            + ", ".join(f"{r['id']} = {r['human']}" for r in n["refused"]),
            "",
        ]
    lines += ["## Disagreements, verbatim", "", "### Points", ""]
    rows = [r for r in p["rows"] if AS_JUDGE[r["human"]] != r["judge"]]
    for r in rows:
        lines += [
            f"**{r['id']} point {r['index']}**: user **{r['human']}**, judge **{r['judge']}**",
            "",
            f"Question: {r['question']}",
            "",
            f"Point: {r['point']}",
            "",
            "Sentence the user clicked:"
            if r["human_sentence"]
            else "Sentence the user clicked: none",
        ]
        if r["human_sentence"]:
            lines += ["", _q(r["human_sentence"])]
        lines += ["", f"Judge note: {r['judge_note']}", ""]
    if not rows:
        lines += ["None.", ""]
    lines += ["### Answers", ""]
    rows = [
        r
        for r in c["rows"]
        if r["human"] != r["judge"]
        or (r["human_faithful"] is not None and r["human_faithful"] != r["judge_faithful"])
    ]
    for r in rows:
        lines += [
            f"**{r['id']}** ({r['type']}): correctness user **{r['human']}**, judge "
            f"**{r['judge']}**; faithful user **{r['human_faithful']}**, judge "
            f"**{r['judge_faithful']}**",
            "",
            f"Question: {r['question']}",
            "",
            "Answer:",
            "",
            _q(r["answer"]),
            "",
            f"User, extra information: {r['human_extra']}"
            + (f"; sentences: {r['human_extra_sentences']}" if r["human_extra_sentences"] else ""),
            "",
            f"Judge extra claims: {json.dumps(r['judge_extra_claims'], ensure_ascii=False)}",
            "",
            f"Judge explanation: {r['judge_explanation']}",
            "",
        ]
    if not rows:
        lines += ["None.", ""]
    lines += ["### near_scope", ""]
    rows = [r for r in n["rows"] if r["human"] != r["judge"]]
    for r in rows:
        lines += [
            f"**{r['id']}**: user **{r['human']}**, judge **{r['judge']}**",
            "",
            f"Question: {r['question']}",
            "",
            "Answer:",
            "",
            _q(r["answer"]),
            "",
            f"Judge explanation: {r['judge_explanation']}",
            "",
        ]
    if not rows:
        lines += ["None.", ""]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    from app.config import get_settings

    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--run-id", required=True)
    ap.add_argument("--dataset", type=Path, help="default: the run's dataset")
    args = ap.parse_args(argv)
    s = get_settings()
    run_dir = Path(s.eval_dir) / "runs" / args.run_id
    config = json.loads((run_dir / "config.json").read_text("utf-8"))
    path = args.dataset or Path(s.eval_dir) / config["dataset"]
    try:
        a = compute(run_dir, {i.id: i for i in ds.load(path)})
    except AgreementError as e:
        print(f"refused: {e}")
        return 1
    a["judge_version"] = config.get("judge_version", 2)
    out = human.human_dir(run_dir)
    (out / "agreement_v2.json").write_text(
        json.dumps(a, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
    )
    md = to_markdown(a)
    (out / "agreement_v2.md").write_text(md, encoding="utf-8", newline="\n")
    print(md)
    return 0


if __name__ == "__main__":
    sys.exit(main())
