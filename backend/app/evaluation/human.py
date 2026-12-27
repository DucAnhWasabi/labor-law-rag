"""Blind human grading of judged answers, and human-judge agreement.

    python -m app.evaluation.human export --run-id ID [--n 20] [--seed 20261225]
    python -m app.evaluation.human export --run-id ID --old-run OLD [--n 20] [--n-old 10]
    python -m app.evaluation.human export-blind --run-id ID [--n-answer 8] [--n-near 4]
    python -m app.evaluation.human export-by-type --run-id ID [--n-answer 12]
    python -m app.evaluation.human correct --run-id ID --item ID --step refusal --value yes \
        --reason "..."
    python -m app.evaluation.grade_web --run-id ID          # grade in the browser
    python -m app.evaluation.human agreement --run-id ID [--source quiz]

`export` picks n judged answers (status ok, answerable, not refused), stratified by
type with a fixed seed, and writes eval/runs/<id>/human/sample.json (ids only: no
judge verdicts). The grading UI shows what the judge saw (question, reference answer,
the answer, cited clauses and clauses named in the answer) but never the judge's
verdict, and saves the human grades in human/grades.json with the judge's labels:

    correctness       correct | partial | incorrect
    faithful          true | false
    references_match  yes | no | none

`agreement` compares human and judge on the graded items: percent agreement and
Cohen's kappa per criterion (linear-weighted kappa as well for correctness, an ordinal
scale), confusion matrices, and the list of disagreements with the judge's explanation.
Output: human/agreement.json and human/agreement.md.

`export --old-run OLD` draws a mixed sample instead: `--n-old` answers to items already
graded by a human in run OLD (its sample), plus answers the human has never graded.
Every answered item that should have been refused (near_scope / off_topic answered by
the system) is in the new part; the rest of the new part is drawn from judged answers
not graded in OLD. Both parts are stratified by type with the seed. The sample keeps
`old_ids`, `new_ids` and `answered_refusal_ids`.

`--source quiz` compares the verdicts computed by the question-by-question page
(quiz_web mode B, human/quiz_grades.json) instead; output human/agreement_quiz.*.
A criterion the grader left undecided ("Không chắc", e.g. faithful = None) is left
out of that criterion's agreement only. Only the criteria the grades have are compared
(quiz format 2 has no references_match). A quiz grading marked invalid is refused:

    python -m app.evaluation.human invalidate --run-id ID --reason "..."

`export-by-type` (the test run's sample) draws `--n-answer` answerable items stratified
by type only, never by judge verdict (the judge is not read), plus every near_scope
item the system answered. `correct` changes one finished refusal / near verdict of
the quiz grades; the old answer and the reason stay in human/quiz_grades.json.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import random
import sys
from collections import Counter
from collections.abc import Sequence
from pathlib import Path

from app.evaluation import dataset as ds
from app.evaluation import report

DEFAULT_N = 20
DEFAULT_SEED = 20261225
CORRECTNESS = ("incorrect", "partial", "correct")  # ordinal, low to high
FAITHFUL = (False, True)
REFERENCES = ("yes", "no", "none")
CRITERIA = {
    "correctness": CORRECTNESS,
    "faithful": FAITHFUL,
    "references_match": REFERENCES,
}


class HumanError(ValueError):
    pass


# ----- files ------------------------------------------------------------------------
def human_dir(run_dir: Path) -> Path:
    return Path(run_dir) / "human"


def sample_path(run_dir: Path) -> Path:
    return human_dir(run_dir) / "sample.json"


def grades_path(run_dir: Path) -> Path:
    return human_dir(run_dir) / "grades.json"


def _write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    ds.write_atomic(path, json.dumps(data, ensure_ascii=False, indent=1) + "\n")


def load_sample(run_dir: Path) -> dict:
    return json.loads(sample_path(run_dir).read_text(encoding="utf-8"))


def load_grades(run_dir: Path) -> dict[str, dict]:
    p = grades_path(run_dir)
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


def save_grade(run_dir: Path, item_id: str, grade: dict, *, now: str | None = None) -> None:
    """Validates one human grade and saves it (atomic rewrite of grades.json)."""
    for key, values in CRITERIA.items():
        if grade.get(key) not in values:
            raise HumanError(f"{key} phải là một trong: {', '.join(map(str, values))}")
    grades = load_grades(run_dir)
    grades[item_id] = {
        **{k: grade[k] for k in CRITERIA},
        "note": str(grade.get("note", "")).strip(),
        "graded_at": now or dt.datetime.now().astimezone().isoformat(timespec="seconds"),
    }
    _write_json(grades_path(run_dir), dict(sorted(grades.items())))


# ----- sampling ---------------------------------------------------------------------
def judged(records: Sequence[dict]) -> dict[str, dict]:
    """Latest ok record per id that has a judge verdict."""
    return {
        i: r
        for i, r in report.last_records(records).items()
        if r["status"] == "ok" and r.get("judge")
    }


def stratified_sample(candidates: dict[str, str], n: int, seed: int = DEFAULT_SEED) -> list[str]:
    """`candidates`: id -> type. Shuffles each type with `seed`, then takes one per type
    in turn (types in sorted order) until n ids are picked. Result in id order."""
    rng = random.Random(seed)
    by_type: dict[str, list[str]] = {}
    for item_id, t in sorted(candidates.items()):
        by_type.setdefault(t, []).append(item_id)
    for ids in by_type.values():
        rng.shuffle(ids)
    picked: list[str] = []
    while len(picked) < min(n, len(candidates)):
        for t in sorted(by_type):
            if by_type[t] and len(picked) < n:
                picked.append(by_type[t].pop())
    return sorted(picked)


def export(run_dir: Path, n: int = DEFAULT_N, seed: int = DEFAULT_SEED, refusals: int = 0) -> dict:
    """`refusals` > 0 also draws that many refused answers (any type), stratified the
    same way, into `refusal_ids` (graded by "was refusing right?" in quiz_web)."""
    path = sample_path(run_dir)
    if path.exists():
        raise HumanError(f"{path} already exists; delete it to draw a new sample")
    records = report.load_records(Path(run_dir) / "results.jsonl")
    recs = judged(records)
    ids = stratified_sample({i: r["type"] for i, r in recs.items()}, n, seed)
    refused = {
        i: r["type"]
        for i, r in report.last_records(records).items()
        if r["status"] == "ok" and r.get("refused")
    }
    data = {
        "run_id": Path(run_dir).name,
        "seed": seed,
        "n": len(ids),
        "candidates": len(recs),
        "created_at": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
        "ids": ids,
    }
    if refusals:
        data["refusal_ids"] = stratified_sample(refused, refusals, seed)
        data["refusal_candidates"] = len(refused)
    _write_json(path, data)
    return data


def answered_refusals(records: Sequence[dict]) -> list[str]:
    """Items that should have been refused but were answered (latest ok record)."""
    return sorted(
        i
        for i, r in report.last_records(records).items()
        if r["status"] == "ok" and not r.get("refused") and r["type"] in ds.REFUSAL
    )


def export_mixed(
    run_dir: Path, old_run_dir: Path, n: int = DEFAULT_N, n_old: int = 10, seed: int = DEFAULT_SEED
) -> dict:
    path = sample_path(run_dir)
    if path.exists():
        raise HumanError(f"{path} already exists; delete it to draw a new sample")
    graded_before = set(load_sample(old_run_dir)["ids"]) | set(load_grades(old_run_dir))
    records = report.load_records(Path(run_dir) / "results.jsonl")
    recs = judged(records)
    old_pool = {i: r["type"] for i, r in recs.items() if i in graded_before}
    if len(old_pool) < n_old:
        raise HumanError(f"only {len(old_pool)} judged answers were graded in {old_run_dir.name}")
    old = stratified_sample(old_pool, n_old, seed)
    near = [i for i in answered_refusals(records) if i not in graded_before]
    n_new = n - n_old - len(near)
    if n_new < 0:
        raise HumanError(
            f"{len(near)} answered refusal items do not fit in {n - n_old} new answers"
        )
    fresh = {i: r["type"] for i, r in recs.items() if i not in graded_before}
    new = stratified_sample(fresh, n_new, seed) + near
    data = {
        "run_id": Path(run_dir).name,
        "seed": seed,
        "n": n_old + len(new),
        "candidates": len(recs),
        "created_at": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
        "ids": sorted(old + new),
        "old_run": Path(old_run_dir).name,
        "old_ids": old,
        "new_ids": sorted(new),
        "answered_refusal_ids": near,
    }
    _write_json(path, data)
    return data


def export_blind(
    run_dir: Path, n_answer: int = 8, n_near: int = 4, seed: int = DEFAULT_SEED
) -> dict:
    """A sample for blind grading that mixes, without saying how:

    - `n_answer` judged answerable answers, some the judge graded correct and some not.
      How many of each is drawn with the seed (at least a quarter of either kind, as far
      as the run has them); each kind is stratified by type.
    - `n_near` near_scope items, answered or refused, also in a proportion drawn with
      the seed.

    The file holds the ids only, in a shuffled order (no judge verdict, no counts)."""
    path = sample_path(run_dir)
    if path.exists():
        raise HumanError(f"{path} already exists; delete it to draw a new sample")
    rng = random.Random(seed)
    records = report.load_records(Path(run_dir) / "results.jsonl")
    recs = judged(records)
    good = {i: r["type"] for i, r in recs.items() if r["judge"]["correctness"] == "correct"}
    bad = {i: r["type"] for i, r in recs.items() if r["judge"]["correctness"] != "correct"}
    lo = max(1, n_answer // 4)
    k = rng.randint(lo, n_answer - lo)
    k = min(max(k, n_answer - len(bad)), len(good))
    answers = stratified_sample(good, k, seed) + stratified_sample(bad, n_answer - k, seed)
    near_recs = {
        i: r
        for i, r in report.last_records(records).items()
        if r["status"] == "ok" and r["type"] == "near_scope"
    }
    answered = sorted(i for i, r in near_recs.items() if not r["refused"])
    refused = sorted(i for i, r in near_recs.items() if r["refused"])
    rng.shuffle(answered)
    rng.shuffle(refused)
    a = rng.randint(0, n_near)
    a = min(max(a, n_near - len(refused)), len(answered))
    near = answered[:a] + refused[: n_near - a]
    ids = answers + near
    rng.shuffle(ids)
    data = {
        "run_id": Path(run_dir).name,
        "seed": seed,
        "n": len(ids),
        "created_at": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
        "ids": ids,
    }
    _write_json(path, data)
    return data


ANSWERABLE_TYPES = ("direct", "paraphrase", "multi_chunk")


def export_by_type(run_dir: Path, n_answer: int = 12, seed: int = DEFAULT_SEED) -> dict:
    """`n_answer` answerable items (status ok, answered or refused), stratified by type
    with the seed, plus every near_scope item the system answered; shuffled ids only.
    Judge verdicts are not read."""
    path = sample_path(run_dir)
    if path.exists():
        raise HumanError(f"{path} already exists; delete it to draw a new sample")
    last = report.last_records(report.load_records(Path(run_dir) / "results.jsonl"))
    ok = {i: r for i, r in last.items() if r["status"] == "ok"}
    answerable = {i: r["type"] for i, r in ok.items() if r["type"] in ANSWERABLE_TYPES}
    answers = stratified_sample(answerable, n_answer, seed)
    near = sorted(i for i, r in ok.items() if r["type"] == "near_scope" and not r["refused"])
    ids = answers + near
    random.Random(seed).shuffle(ids)
    data = {
        "run_id": Path(run_dir).name,
        "seed": seed,
        "design": f"{n_answer} answerable items stratified by type, and every answered "
        "near_scope item; judge verdicts not read",
        "n": len(ids),
        "created_at": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
        "ids": ids,
    }
    _write_json(path, data)
    return data


# ----- agreement --------------------------------------------------------------------
def cohen_kappa(a: Sequence, b: Sequence, labels: Sequence) -> float | None:
    """Unweighted Cohen's kappa; None when chance agreement is 1 (undefined)."""
    n = len(a)
    if n == 0 or n != len(b):
        return None
    po = sum(x == y for x, y in zip(a, b, strict=True)) / n
    ca, cb = Counter(a), Counter(b)
    pe = sum(ca[k] * cb[k] for k in labels) / (n * n)
    return None if pe == 1 else (po - pe) / (1 - pe)


def weighted_kappa(a: Sequence, b: Sequence, labels: Sequence) -> float | None:
    """Linear-weighted kappa for an ordinal scale (`labels` low to high)."""
    n, k = len(a), len(labels)
    if n == 0 or n != len(b) or k < 2:
        return None
    idx = {lab: i for i, lab in enumerate(labels)}
    ca, cb = Counter(a), Counter(b)

    def w(i: int, j: int) -> float:
        return abs(i - j) / (k - 1)

    observed = sum(w(idx[x], idx[y]) for x, y in zip(a, b, strict=True)) / n
    expected = sum(w(idx[x], idx[y]) * ca[x] * cb[y] / (n * n) for x in labels for y in labels)
    return None if expected == 0 else 1 - observed / expected


def confusion(a: Sequence, b: Sequence, labels: Sequence) -> dict[str, dict[str, int]]:
    """Rows: human label; columns: judge label."""
    m = {str(x): {str(y): 0 for y in labels} for x in labels}
    for x, y in zip(a, b, strict=True):
        m[str(x)][str(y)] += 1
    return m


def quiz_grades(run_dir: Path) -> dict[str, dict]:
    """Finished, answered (not refused) items of human/quiz_grades.json, as grades.
    Answered items that should have been refused (no judge verdict) are left out."""
    p = human_dir(run_dir) / "quiz_grades.json"
    if not p.exists():
        return {}
    body = json.loads(p.read_text(encoding="utf-8"))
    if body.get("invalid"):
        raise HumanError(
            f"{p} is marked invalid ({body['invalid']['reason']}); its grades are not used"
        )
    items = body["items"]
    return {
        i: {**m["result"], "note": ""}
        for i, m in items.items()
        if m.get("result") and not m["result"]["refused"] and not m["result"].get("near_scope")
    }


def agreement(run_dir: Path, source: str = "grades", ids: Sequence[str] | None = None) -> dict:
    """`ids`: compare only these sampled items (default: the whole sample)."""
    sample = load_sample(run_dir)
    ids = list(sample["ids"] if ids is None else ids)
    grades = load_grades(run_dir) if source == "grades" else quiz_grades(run_dir)
    recs = judged(report.load_records(Path(run_dir) / "results.jsonl"))
    graded = [i for i in ids if i in grades and i in recs]
    missing = [i for i in ids if i not in grades]
    out: dict = {
        "source": source,
        "ids": ids,
        "n_sample": len(ids),
        "n_graded": len(graded),
        "missing": missing,
    }
    # Criteria the grades have (quiz format 2 does not ask references_match).
    crit = {k: v for k, v in CRITERIA.items() if all(k in grades[i] for i in graded)}
    out["criteria"] = list(crit)
    for key, labels in crit.items():
        decided = [i for i in graded if grades[i][key] is not None]  # None: "Không chắc"
        h = [grades[i][key] for i in decided]
        j = [recs[i]["judge"][key] for i in decided]
        agree = sum(x == y for x, y in zip(h, j, strict=True))
        entry = {
            "n": len(decided),
            "undecided": [i for i in graded if grades[i][key] is None],
            "agree": agree,
            "percent": agree / len(decided) if decided else None,
            "kappa": cohen_kappa(h, j, labels),
            "confusion_human_x_judge": confusion(h, j, labels),
        }
        if key == "correctness":
            entry["weighted_kappa"] = weighted_kappa(h, j, labels)
        out[key] = entry

    def differs(i: str, k: str) -> bool:
        return grades[i][k] is not None and grades[i][k] != recs[i]["judge"][k]

    out["disagreements"] = [
        {
            "id": i,
            **{
                k: {"human": grades[i][k], "judge": recs[i]["judge"][k]}
                for k in crit
                if differs(i, k)
            },
            "human_note": grades[i].get("note", ""),
            "judge_explanation": recs[i]["judge"].get("explanation", ""),
            "human_detail": {
                k: grades[i][k] for k in ("points", "extra", "extra_sentences") if k in grades[i]
            },
            "judge_detail": {
                "points": [p.get("status") for p in recs[i]["judge"].get("points", [])],
                "extra_claims": recs[i]["judge"].get("extra_claims", []),
            },
        }
        for i in graded
        if any(differs(i, k) for k in crit)
    ]
    return out


def _num(x: float | None, pct: bool = False) -> str:
    if x is None:
        return "n/a"
    return f"{x:.0%}" if pct else f"{x:.2f}"


def groups(run_dir: Path) -> dict[str, list[str]]:
    """Answered items of a mixed sample, by group; answered refusal items (no judge
    verdict) are left out. A plain sample has one group, "all"."""
    sample = load_sample(run_dir)
    out_ = set(sample.get("answered_refusal_ids", []))
    g = {"all": [i for i in sample["ids"] if i not in out_]}
    if "old_ids" in sample:
        g["graded before"] = [i for i in sample["old_ids"] if i not in out_]
        g["never graded"] = [i for i in sample["new_ids"] if i not in out_]
    return g


def to_markdown(
    result: dict, run_id: str, questions: dict[str, str] | None = None, title: str = ""
) -> str:
    quiz = result.get("source") == "quiz"
    src = "quiz_grades.json" if quiz else "grades.json"
    questions = questions or {}
    lines = [
        f"# Human vs judge agreement: {run_id}" + (f" ({title})" if title else ""),
        "",
        "Produced by `python -m app.evaluation.human agreement --run-id "
        f"{run_id}{' --source quiz' if quiz else ''}` from `human/{src}` (blind human "
        "grades) and `results.jsonl`.",
        "",
        f"Graded {result['n_graded']} of {result['n_sample']} sampled answers.",
        "",
        "| criterion | agree | % | Cohen's kappa | weighted kappa | left out (unsure) |",
        "|---|---|---|---|---|---|",
    ]
    crit = result.get("criteria", list(CRITERIA))
    for key in crit:
        e = result[key]
        n = e.get("n", result["n_graded"])
        lines.append(
            f"| {key} | {e['agree']}/{n} | {_num(e['percent'], True)} | "
            f"{_num(e['kappa'])} | {_num(e.get('weighted_kappa'))} | "
            f"{len(e.get('undecided', []))} |"
        )
    for key in crit:
        labels = CRITERIA[key]
        m = result[key]["confusion_human_x_judge"]
        cols = [str(x) for x in labels]
        lines += ["", f"## {key} (rows: human, columns: judge)", ""]
        lines += ["| human \\ judge | " + " | ".join(cols) + " |", "|---" * (len(cols) + 1) + "|"]
        lines += [f"| {r} | " + " | ".join(str(m[r][c]) for c in cols) + " |" for r in cols]
    lines += ["", "## Disagreements", ""]
    for d in result["disagreements"]:
        diffs = ", ".join(
            f"{k}: human={v['human']} judge={v['judge']}" for k, v in d.items() if k in crit
        )
        lines.append(f"- **{d['id']}**: {diffs}")
        if d["id"] in questions:
            lines.append(f"  - question: {questions[d['id']]}")
        if d["human_note"]:
            lines.append(f"  - human note: {d['human_note']}")
        hd, jd = d.get("human_detail", {}), d.get("judge_detail", {})
        if hd.get("points") is not None:
            lines.append(f"  - points, human: {hd['points']}; judge: {jd.get('points')}")
        if hd.get("extra") is not None:
            sents = " / ".join(hd.get("extra_sentences") or []) or "-"
            lines.append(f"  - extra, human: {hd['extra']} ({sents})")
        for c in jd.get("extra_claims") or []:
            lines.append(f"  - judge extra claim ({c.get('kind')}): {c.get('claim')}")
        lines.append(f"  - judge: {d['judge_explanation']}")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    from app.config import get_settings

    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument(
        "command",
        choices=(
            "export",
            "export-blind",
            "export-by-type",
            "agreement",
            "invalidate",
            "correct",
        ),
    )
    ap.add_argument("--run-id", required=True)
    ap.add_argument("--n", type=int, default=DEFAULT_N)
    ap.add_argument("--seed", type=int, default=DEFAULT_SEED)
    ap.add_argument("--refusals", type=int, default=0, help="also draw N refused answers")
    ap.add_argument("--source", choices=("grades", "quiz"), default="grades")
    ap.add_argument("--old-run", help="mixed sample: n-old answers graded in this run + new ones")
    ap.add_argument("--n-old", type=int, default=10)
    ap.add_argument("--reason", default="", help="invalidate: why the quiz grades are unusable")
    ap.add_argument(
        "--n-answer", type=int, help="answerable items (export-blind 8, export-by-type 12)"
    )
    ap.add_argument("--n-near", type=int, default=4, help="export-blind: near_scope items")
    ap.add_argument("--item", help="correct: item id")
    ap.add_argument("--step", choices=("refusal", "near"), help="correct: which verdict")
    ap.add_argument("--value", help="correct: the new value")
    args = ap.parse_args(argv)
    runs = get_settings().eval_dir / "runs"
    run_dir = runs / args.run_id
    if args.command == "invalidate":
        from app.evaluation import quiz_grade

        mark = quiz_grade.mark_invalid(run_dir, args.reason)
        print(f"{quiz_grade.path_of(run_dir)} marked invalid: {mark['reason']}")
        return 0
    if args.command == "correct":
        from app.evaluation import quiz_grade

        if not (args.item and args.step and args.value):
            ap.error("correct needs --item, --step and --value")
        result = quiz_grade.QuizGrades(run_dir).correct(
            args.item, args.step, args.value, args.reason
        )
        print(f"{args.item}: {result}")
        return 0
    if args.command == "export-by-type":
        data = export_by_type(run_dir, args.n_answer or 12, args.seed)
        print(f"{data['n']} items for blind grading -> {sample_path(run_dir)}")
        return 0
    if args.command == "export-blind":
        data = export_blind(run_dir, args.n_answer or 8, args.n_near, args.seed)
        print(f"{data['n']} answers for blind grading -> {sample_path(run_dir)}")
        return 0
    if args.command == "export" and args.old_run:
        data = export_mixed(run_dir, runs / args.old_run, args.n, args.n_old, args.seed)
        print(
            f"{data['n']} answers ({len(data['old_ids'])} graded before in {args.old_run}, "
            f"{len(data['new_ids'])} new, of which {len(data['answered_refusal_ids'])} answered "
            f"refusal items) -> {sample_path(run_dir)}"
        )
        return 0
    if args.command == "export":
        data = export(run_dir, args.n, args.seed, args.refusals)
        print(f"{data['n']} of {data['candidates']} judged answers -> {sample_path(run_dir)}")
        return 0
    stem = "agreement" if args.source == "grades" else "agreement_quiz"
    config_path = run_dir / "config.json"
    questions: dict[str, str] = {}
    if config_path.exists():
        dataset = get_settings().eval_dir / json.loads(config_path.read_text("utf-8"))["dataset"]
        if dataset.exists():
            questions = {i.id: i.question for i in ds.load(dataset)}
    if args.source == "quiz" and "old_ids" in load_sample(run_dir):
        result = {name: agreement(run_dir, "quiz", ids) for name, ids in groups(run_dir).items()}
        _write_json(human_dir(run_dir) / f"{stem}.json", result)
        md = "\n".join(
            to_markdown(r, args.run_id, questions, f"{name}, {len(r['ids'])} answers")
            for name, r in result.items()
        )
        ds.write_atomic(human_dir(run_dir) / f"{stem}.md", md)
        print(md)
        return 0
    result = agreement(run_dir, args.source)
    _write_json(human_dir(run_dir) / f"{stem}.json", result)
    md = to_markdown(result, args.run_id, questions)
    ds.write_atomic(human_dir(run_dir) / f"{stem}.md", md)
    print(md)
    return 0


if __name__ == "__main__":
    sys.exit(main())
