"""Question-by-question blind grading of a run's answers (mode B of quiz_web).

The judge's verdict is never shown. For an answered item the grader answers, one
question at a time:

1. for each required point: is it in the answer?
       covered (yes, right) | incomplete (yes, but partly) | wrong (yes, but wrong) |
       missing (not mentioned)
2. apart from the points just graded, does the answer say anything that is not right?
       no | unsupported (not in the clauses given to the model, but not against the law)
       | wrong (wrong or against the law) | unsure
   "unsupported" and "wrong" also record which sentences.
3. are the Điều/Khoản numbers written in the answer text right?
       yes | no | none (the text writes no number)

For a refused item there is one question: was refusing right? yes | no | unsure.

For an item that should have been refused (near_scope / off_topic) but was answered,
there is also one question, about the answer (ADR 0012):
       ok (says the Code does not settle it, claims nothing beyond the clauses) |
       invented (states something not in the clauses given to the model, or against
       the law) | should_refuse (not wrong, but it should have refused) | unsure
These items have no judge verdict, so they are not part of the human-judge agreement.

The verdict is computed, with the judge v2 rule (`judge.correctness_of`): a wrong point
or a "wrong" extra -> incorrect; otherwise a point incomplete or missing -> partial;
otherwise correct. "Incomplete" counts as missing, because the point was not fully
stated. Faithful: no -> true; unsupported or wrong -> false; unsure -> undecided, left
out of the agreement on faithfulness (correctness then follows the points alone).
Judge v2 sorts the extra claims the same way (ADR 0012).

Answers are saved at once in eval/runs/<id>/human/quiz_grades.json, each with a
sequence number; "back" removes the newest answer, across items and after a restart.
"""

from __future__ import annotations

import datetime as dt
import json
import re
from pathlib import Path

from app.evaluation import dataset as ds
from app.evaluation import human
from app.evaluation.judge import correctness_of

POINT_VALUES = ("covered", "incomplete", "wrong", "missing")
EXTRA_VALUES = ("no", "unsupported", "wrong", "unsure")
REFERENCE_VALUES = ("yes", "no", "none")
REFUSAL_VALUES = ("yes", "no", "unsure")
NEAR_VALUES = ("ok", "invented", "should_refuse", "unsure")
_AS_STATUS = {"covered": "covered", "incomplete": "missing", "wrong": "wrong", "missing": "missing"}
_FAITHFUL = {"no": True, "unsupported": False, "wrong": False, "unsure": None}
_NEEDS_SENTENCES = ("unsupported", "wrong")
VERSION = 1


class QuizError(ValueError):
    pass


def path_of(run_dir: Path) -> Path:
    return human.human_dir(run_dir) / "quiz_grades.json"


def split_sentences(answer: str) -> list[str]:
    out = []
    for line in answer.split("\n"):
        out += [s.strip() for s in re.split(r"(?<=[.!?;])\s+", line) if s.strip()]
    return out


# ----- one item -----------------------------------------------------------------------
def latest(answers: list[dict]) -> dict:
    """Step key -> newest answer; point steps keyed ("point", idx)."""
    out: dict = {}
    for a in answers:
        out[("point", a["idx"]) if a["step"] == "point" else a["step"]] = a
    return out


def next_step(
    refused: bool, n_points: int, answers: list[dict], near: bool = False
) -> tuple[str, int | None]:
    """("refusal" | "near" | "point" | "extra" | "references" | "done", point index).

    `near`: the item should have been refused (no required points) but was answered."""
    got = latest(answers)
    if refused:
        return ("done", None) if "refusal" in got else ("refusal", None)
    if near:
        return ("done", None) if "near" in got else ("near", None)
    for i in range(n_points):
        if ("point", i) not in got:
            return "point", i
    for step in ("extra", "references"):
        if step not in got:
            return step, None
    return "done", None


def compute(refused: bool, n_points: int, answers: list[dict], near: bool = False) -> dict | None:
    """The verdict of a finished item (None until it is finished)."""
    if next_step(refused, n_points, answers, near)[0] != "done":
        return None
    got = latest(answers)
    if refused:
        return {"refused": True, "refusal_correct": got["refusal"]["value"]}
    if near:
        return {"refused": False, "near_scope": True, "near_answer": got["near"]["value"]}
    points = [got[("point", i)]["value"] for i in range(n_points)]
    extra = got["extra"]
    wrong = ["wrong extra claim"] if extra["value"] == "wrong" else []
    return {
        "refused": False,
        "points": points,
        "correctness": correctness_of([_AS_STATUS[p] for p in points], wrong),
        "required_covered": points.count("covered"),
        "required_total": n_points,
        "extra": extra["value"],
        "faithful": _FAITHFUL[extra["value"]],
        "extra_sentences": extra.get("sentences", []),
        "references_match": got["references"]["value"],
    }


_ALLOWED = {
    "point": POINT_VALUES,
    "extra": EXTRA_VALUES,
    "references": REFERENCE_VALUES,
    "refusal": REFUSAL_VALUES,
    "near": NEAR_VALUES,
}


# ----- the file -----------------------------------------------------------------------
class QuizGrades:
    """quiz_grades.json of one run: {"version", "items": {id: {"answers", "result"}}}."""

    def __init__(self, run_dir: Path, *, clock=None) -> None:
        self.path = path_of(run_dir)
        self.clock = clock or (lambda: dt.datetime.now().astimezone().isoformat(timespec="seconds"))
        self.items: dict[str, dict] = {}
        self.reload()

    def reload(self) -> None:
        if self.path.exists():
            self.items = json.loads(self.path.read_text(encoding="utf-8"))["items"]
        else:
            self.items = {}

    def _save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        body = {"version": VERSION, "items": dict(sorted(self.items.items()))}
        ds.write_atomic(self.path, json.dumps(body, ensure_ascii=False, indent=1) + "\n")

    def answers(self, item_id: str) -> list[dict]:
        return self.items.get(item_id, {}).get("answers", [])

    def _seq(self) -> int:
        return max((a["seq"] for m in self.items.values() for a in m["answers"]), default=0) + 1

    def answer(
        self,
        item_id: str,
        refused: bool,
        n_points: int,
        step: str,
        value: str,
        *,
        near: bool = False,
        **extra,
    ) -> dict | None:
        """Saves one answer to the current step; returns the verdict if the item is now
        finished."""
        self.reload()
        expected, idx = next_step(refused, n_points, self.answers(item_id), near)
        if step != expected or (step == "point" and extra.get("idx") != idx):
            raise QuizError(f"{item_id}: đang chờ câu hỏi {expected}, không phải {step}")
        if value not in _ALLOWED[step]:
            raise QuizError(f"{step}: giá trị phải là một trong {_ALLOWED[step]}")
        if step == "extra" and value in _NEEDS_SENTENCES and not extra.get("sentences"):
            raise QuizError("Chọn ít nhất một câu có vấn đề.")
        entry = {"step": step, "value": value, "seq": self._seq(), "at": self.clock(), **extra}
        m = self.items.setdefault(item_id, {"answers": []})
        m["answers"].append(entry)
        m["result"] = compute(refused, n_points, m["answers"], near)
        self._save()
        return m["result"]

    def back(self, n_points_of, refused_of, near_of=lambda _i: False) -> str | None:
        """Removes the newest answer of the whole grading; returns its item id."""
        self.reload()
        newest = None
        for item_id, m in self.items.items():
            for a in m["answers"]:
                if newest is None or a["seq"] > newest[1]:
                    newest = (item_id, a["seq"])
        if newest is None:
            return None
        item_id, seq = newest
        m = self.items[item_id]
        m["answers"] = [a for a in m["answers"] if a["seq"] != seq]
        if m["answers"]:
            m["result"] = compute(
                refused_of(item_id), n_points_of(item_id), m["answers"], near_of(item_id)
            )
        else:
            del self.items[item_id]
        self._save()
        return item_id
