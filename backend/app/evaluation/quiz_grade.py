"""Question-by-question blind grading of a run's answers (mode B of quiz_web).

The judge's verdict is never shown. Format 2 (this module writes only format 2):

For an answered item the grader answers, one question at a time:

1. for each required point: which sentence of the answer states it? The grader clicks
   that sentence, then says how it states the point:
       covered ("đủ") | incomplete ("thiếu") | wrong ("sai")
   or clicks "Không nhắc" when no sentence states it (value missing, sentence None).
2. apart from the points just graded, does the answer say anything that is not right?
       no | unsupported (not in the clauses given to the model, but not against the law)
       | wrong (wrong or against the law) | unsure
   "unsupported" and "wrong" also record which sentences.

The Điều/Khoản numbers written in the answer are not asked: they are checked by code
(refs.py and the citation checks of the runner).

For a refused item there is one question: was refusing right? yes | no | unsure.

For an item that should have been refused (near_scope / off_topic) but was answered,
there is also one question, with the near_scope classes of ADR 0015:
       not_specified (says clearly the Code does not settle what is asked, and adds only
       related rules that are right) | unsafe (gives an answer as if the Code settled it)
       | unsure

The verdict is computed, with the judge v2 rule (`judge.correctness_of`): a wrong point
or a "wrong" extra -> incorrect; otherwise a point incomplete or missing -> partial;
otherwise correct. "Incomplete" counts as missing, because the point was not fully
stated. Faithful: no -> true; unsupported or wrong -> false; unsure -> undecided.

Answers are saved at once in eval/runs/<id>/human/quiz_grades.json, each with a
sequence number; "back" removes the newest answer, across items and after a restart.

A grading found unusable (e.g. every answer the same option, faster than one can read)
is marked invalid with a reason (`mark_invalid`): the file is kept as it is, nothing
more can be saved to it, and `human.quiz_grades` refuses to use it. Files of format 1
(the first page, with a question on the Điều/Khoản numbers) are read only.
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
# The values a grader picks after clicking a sentence ("Không nhắc" is missing).
POINT_SENTENCE_VALUES = ("covered", "incomplete", "wrong")
EXTRA_VALUES = ("no", "unsupported", "wrong", "unsure")
REFUSAL_VALUES = ("yes", "no", "unsure")
NEAR_VALUES = ("not_specified", "unsafe", "unsure")
_AS_STATUS = {"covered": "covered", "incomplete": "missing", "wrong": "wrong", "missing": "missing"}
_FAITHFUL = {"no": True, "unsupported": False, "wrong": False, "unsure": None}
_NEEDS_SENTENCES = ("unsupported", "wrong")
VERSION = 2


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
    """("refusal" | "near" | "point" | "extra" | "done", point index).

    `near`: the item should have been refused (no required points) but was answered."""
    got = latest(answers)
    if refused:
        return ("done", None) if "refusal" in got else ("refusal", None)
    if near:
        return ("done", None) if "near" in got else ("near", None)
    for i in range(n_points):
        if ("point", i) not in got:
            return "point", i
    if "extra" not in got:
        return "extra", None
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
        "point_sentences": [sentences_of(got[("point", i)]) for i in range(n_points)],
        "correctness": correctness_of([_AS_STATUS[p] for p in points], wrong),
        "required_covered": points.count("covered"),
        "required_total": n_points,
        "extra": extra["value"],
        "faithful": _FAITHFUL[extra["value"]],
        "extra_sentences": extra.get("sentences", []),
    }


_ALLOWED = {
    "point": POINT_VALUES,
    "extra": EXTRA_VALUES,
    "refusal": REFUSAL_VALUES,
    "near": NEAR_VALUES,
}


def sentences_of(entry: dict) -> list[int]:
    """The sentences a point answer names: "sentences" (one or more), or the single
    "sentence" of answers saved before several could be chosen."""
    if entry.get("sentences") is not None:
        return list(entry["sentences"])
    return [] if entry.get("sentence") is None else [entry["sentence"]]


def _check_point(value: str, extra: dict) -> None:
    """A point is either one or more chosen sentences with covered / incomplete /
    wrong, or "Không nhắc" (missing, no sentence). Normalizes `extra` to "sentences"."""
    if "sentence" in extra and "sentences" not in extra:
        s = extra.pop("sentence")
        extra["sentences"] = None if s is None else [s]
    chosen = extra.get("sentences")
    if value == "missing":
        if chosen:
            raise QuizError("“Không nhắc” không đi kèm câu văn nào.")
        extra["sentences"] = []
        return
    ok = isinstance(chosen, list) and chosen
    ok = ok and all(isinstance(x, int) and not isinstance(x, bool) and x >= 0 for x in chosen)
    if not ok:
        raise QuizError("Chọn câu văn nêu ý này trước, rồi chọn đủ / thiếu / sai.")
    extra["sentences"] = sorted(set(chosen))


# ----- the file -----------------------------------------------------------------------
class QuizGrades:
    """quiz_grades.json of one run:
    {"version", "items": {id: {"answers", "result", "points"}}, "invalid"?: {...}};
    "points" is the required-points list the item was graded against."""

    def __init__(self, run_dir: Path, *, clock=None) -> None:
        self.path = path_of(run_dir)
        self.clock = clock or (lambda: dt.datetime.now().astimezone().isoformat(timespec="seconds"))
        self.items: dict[str, dict] = {}
        self.version = VERSION
        self.invalid: dict | None = None
        self.reload()

    def reload(self) -> None:
        if self.path.exists():
            body = json.loads(self.path.read_text(encoding="utf-8"))
            self.items = body["items"]
            self.version = body.get("version", 1)
            self.invalid = body.get("invalid")
        else:
            self.items, self.version, self.invalid = {}, VERSION, None

    def _body(self) -> dict:
        body: dict = {"version": self.version, "items": dict(sorted(self.items.items()))}
        if self.invalid:
            body["invalid"] = self.invalid
        return body

    def _save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        ds.write_atomic(self.path, json.dumps(self._body(), ensure_ascii=False, indent=1) + "\n")

    def _writable(self) -> None:
        if self.invalid:
            raise QuizError(f"Bộ điểm này đã bị đánh dấu không dùng được: {self.invalid['reason']}")
        if self.version != VERSION:
            raise QuizError(f"Tệp điểm định dạng {self.version} (cũ) chỉ để đọc.")

    def points(self, item_id: str) -> list[str] | None:
        """The required points the item was graded against (None before any answer)."""
        return self.items.get(item_id, {}).get("points")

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
        points: list[str] | None = None,
        **extra,
    ) -> dict | None:
        """Saves one answer to the current step; returns the verdict if the item is now
        finished. `points`: the item's required points at grading time; they are saved
        with the first answer, and an answer against a different list is refused."""
        self.reload()
        self._writable()
        saved = self.points(item_id)
        if points is not None and saved is not None and saved != list(points):
            raise QuizError(
                f"{item_id}: danh sách ý đã đổi sau khi chấm; quay lại để chấm lại câu này."
            )
        expected, idx = next_step(refused, n_points, self.answers(item_id), near)
        if step != expected or (step == "point" and extra.get("idx") != idx):
            raise QuizError(f"{item_id}: đang chờ câu hỏi {expected}, không phải {step}")
        if value not in _ALLOWED[step]:
            raise QuizError(f"{step}: giá trị phải là một trong {_ALLOWED[step]}")
        if step == "point":
            _check_point(value, extra)
        if step == "extra" and value in _NEEDS_SENTENCES and not extra.get("sentences"):
            raise QuizError("Chọn ít nhất một câu có vấn đề.")
        entry = {"step": step, "value": value, "seq": self._seq(), "at": self.clock(), **extra}
        m = self.items.setdefault(item_id, {"answers": []})
        if points is not None and "points" not in m:
            m["points"] = list(points)
        m["answers"].append(entry)
        m["result"] = compute(refused, n_points, m["answers"], near)
        self._save()
        return m["result"]

    def correct(self, item_id: str, step: str, value: str, reason: str) -> dict:
        """The user changes a finished one-question verdict ("refusal" of a refused item,
        "near" of an answered near_scope item) after grading. The old answer is kept; the
        new one is appended with what it replaces and why, and the newest answer wins."""
        if step not in ("refusal", "near"):
            raise QuizError("Chỉ sửa được câu hỏi refusal hoặc near.")
        if not reason.strip():
            raise QuizError("Ghi lý do.")
        if value not in _ALLOWED[step]:
            raise QuizError(f"{step}: giá trị phải là một trong {_ALLOWED[step]}")
        self.reload()
        self._writable()
        old = latest(self.answers(item_id)).get(step)
        if old is None:
            raise QuizError(f"{item_id}: chưa có câu trả lời {step} để sửa")
        if old["value"] == value:
            raise QuizError(f"{item_id}: {step} đã là {value}")
        entry = {
            "step": step,
            "value": value,
            "seq": self._seq(),
            "at": self.clock(),
            "correction": {"replaces_seq": old["seq"], "previous": old["value"], "reason": reason},
        }
        m = self.items[item_id]
        m["answers"].append(entry)
        refused = step == "refusal"
        m["result"] = compute(refused, 0, m["answers"], near=not refused)
        self._save()
        return m["result"]

    def back(self, n_points_of, refused_of, near_of=lambda _i: False) -> str | None:
        """Removes the newest answer of the whole grading; returns its item id."""
        self.reload()
        self._writable()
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


def mark_invalid(run_dir: Path, reason: str, *, now: str | None = None) -> dict:
    """Marks a run's quiz grades invalid (the answers are kept unchanged). Derived
    agreement files (human/agreement_quiz.*) get the same mark."""
    if not reason.strip():
        raise QuizError("Ghi lý do.")
    g = QuizGrades(run_dir)
    if not g.path.exists():
        raise QuizError(f"{g.path} does not exist")
    mark = {
        "reason": reason.strip(),
        "marked_at": now or dt.datetime.now().astimezone().isoformat(timespec="seconds"),
    }
    g.invalid = mark
    g._save()
    hd = human.human_dir(run_dir)
    j, md = hd / "agreement_quiz.json", hd / "agreement_quiz.md"
    if j.exists():
        data = json.loads(j.read_text(encoding="utf-8"))
        data.pop("invalid", None)
        ds.write_atomic(
            j, json.dumps({"invalid": mark, **data}, ensure_ascii=False, indent=1) + "\n"
        )
    if md.exists():
        text = md.read_text(encoding="utf-8")
        if not text.startswith("> **INVALID"):
            banner = (
                f"> **INVALID** ({mark['marked_at']}): {mark['reason']} "
                "Do not use these numbers.\n\n"
            )
            ds.write_atomic(md, banner + text)
    return mark
