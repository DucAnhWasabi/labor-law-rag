"""Mode B logic: the verdict is computed with the judge v2 rule, every answer is saved
at once, back removes the newest answer across items and after a restart."""

import json

import pytest

from app.evaluation import quiz_grade as qg

T0 = "2026-12-25T10:00:00+07:00"


def _answers(points, extra="no", refs="yes", sentences=None):
    out = [{"step": "point", "idx": i, "value": v} for i, v in enumerate(points)]
    out.append({"step": "extra", "value": extra, "sentences": sentences or []})
    out.append({"step": "references", "value": refs})
    return out


@pytest.mark.parametrize(
    ("points", "expected"),
    [
        (["covered", "covered"], "correct"),
        (["covered", "incomplete"], "partial"),  # partly stated counts as missing
        (["covered", "missing"], "partial"),
        (["missing", "missing"], "partial"),
        (["covered", "wrong"], "incorrect"),
        (["wrong", "missing"], "incorrect"),
    ],
)
def test_verdict_follows_the_judge_v2_rule(points, expected) -> None:
    r = qg.compute(False, len(points), _answers(points))
    assert r["correctness"] == expected
    assert r["required_covered"] == points.count("covered") and r["required_total"] == 2


@pytest.mark.parametrize(
    ("extra", "points", "faithful", "expected"),
    [
        ("no", ["covered"], True, "correct"),
        # not in the clauses but not against the law: unfaithful, still correct
        ("unsupported", ["covered"], False, "correct"),
        ("unsupported", ["missing"], False, "partial"),
        # wrong or against the law: unfaithful and incorrect, whatever the points
        ("wrong", ["covered"], False, "incorrect"),
        ("wrong", ["missing"], False, "incorrect"),
        # unsure: faithfulness undecided (left out of agreement), points decide
        ("unsure", ["covered"], None, "correct"),
        ("unsure", ["incomplete"], None, "partial"),
    ],
)
def test_step_two_extra_information(extra, points, faithful, expected) -> None:
    sentences = ["Câu thêm."] if extra in ("unsupported", "wrong") else None
    r = qg.compute(False, 1, _answers(points, extra, sentences=sentences))
    assert (r["faithful"], r["correctness"], r["extra"]) == (faithful, expected, extra)
    assert r["extra_sentences"] == (sentences or [])


def test_references_and_refusal() -> None:
    assert qg.compute(False, 1, _answers(["covered"], refs="none"))["references_match"] == "none"
    assert qg.compute(True, 0, [{"step": "refusal", "value": "no"}]) == {
        "refused": True,
        "refusal_correct": "no",
    }
    assert qg.compute(False, 2, _answers(["covered"])[:1]) is None  # not finished


def test_next_step_order() -> None:
    assert qg.next_step(True, 0, []) == ("refusal", None)
    assert qg.next_step(False, 2, []) == ("point", 0)
    a = [{"step": "point", "idx": 0, "value": "covered"}]
    assert qg.next_step(False, 2, a) == ("point", 1)
    a.append({"step": "point", "idx": 1, "value": "wrong"})
    assert qg.next_step(False, 2, a) == ("extra", None)
    a.append({"step": "extra", "value": "no"})
    assert qg.next_step(False, 2, a) == ("references", None)


def test_saved_at_once_back_and_restart(tmp_path) -> None:
    g = qg.QuizGrades(tmp_path, clock=lambda: T0)
    assert g.answer("x", False, 1, "point", "covered", idx=0) is None
    saved = json.loads(qg.path_of(tmp_path).read_text(encoding="utf-8"))
    assert saved["items"]["x"]["answers"][0]["value"] == "covered"  # on disk already
    g.answer("x", False, 1, "extra", "no")
    result = g.answer("x", False, 1, "references", "yes")
    assert result["correctness"] == "correct"
    g.answer("r", True, 0, "refusal", "yes")
    with pytest.raises(qg.QuizError):  # answering a step that is not the current one
        g.answer("x", False, 1, "references", "no")
    restarted = qg.QuizGrades(tmp_path, clock=lambda: T0)
    n_points = {"x": 1, "r": 0}.get
    refused = {"x": False, "r": True}.get
    assert restarted.back(n_points, refused) == "r"
    assert "r" not in restarted.items
    assert restarted.back(n_points, refused) == "x"  # back across items
    assert qg.next_step(False, 1, restarted.answers("x")) == ("references", None)
    assert restarted.items["x"]["result"] is None
    assert qg.QuizGrades(tmp_path).answers("x") == restarted.answers("x")


@pytest.mark.parametrize("value", ["unsupported", "wrong"])
def test_extra_issue_needs_a_sentence_and_values_are_checked(tmp_path, value) -> None:
    g = qg.QuizGrades(tmp_path)
    g.answer("x", False, 0, "extra", "unsure")
    with pytest.raises(qg.QuizError):
        g.answer("x", False, 0, "references", "maybe")
    g2 = qg.QuizGrades(tmp_path / "other")
    with pytest.raises(qg.QuizError, match="Chọn ít nhất một câu"):
        g2.answer("y", False, 0, "extra", value)
    with pytest.raises(qg.QuizError):
        g2.answer("y", False, 0, "extra", "yes")  # the old two-way value is gone
    assert g2.answer("y", False, 0, "extra", value, sentences=["Câu."]) is None


def test_split_sentences() -> None:
    assert qg.split_sentences("Câu một. Câu hai; câu ba\nDòng hai") == [
        "Câu một.",
        "Câu hai;",
        "câu ba",
        "Dòng hai",
    ]


@pytest.mark.parametrize("value", qg.NEAR_VALUES)
def test_answered_refusal_item_has_one_question(tmp_path, value) -> None:
    """near_scope answered by the system: one question about the answer, no points."""
    assert qg.next_step(False, 0, [], near=True) == ("near", None)
    g = qg.QuizGrades(tmp_path, clock=lambda: T0)
    with pytest.raises(qg.QuizError):
        g.answer("n", False, 0, "extra", "no", near=True)  # not the current step
    with pytest.raises(qg.QuizError):
        g.answer("n", False, 0, "near", "yes", near=True)  # not a near value
    result = g.answer("n", False, 0, "near", value, near=True)
    assert result == {"refused": False, "near_scope": True, "near_answer": value}
    assert "near" not in g.items["n"]["answers"][0]  # the flag is not stored as an answer field
    assert g.back({"n": 0}.get, {"n": False}.get, {"n": True}.get) == "n"
    assert "n" not in g.items
