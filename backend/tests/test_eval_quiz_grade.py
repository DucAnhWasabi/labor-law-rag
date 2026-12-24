"""Mode B logic: the verdict is computed with the judge v2 rule, every answer is saved
at once, back removes the newest answer across items and after a restart."""

import json

import pytest

from app.evaluation import quiz_grade as qg

T0 = "2026-12-25T10:00:00+07:00"


def _answers(points, unsupported="no", refs="yes", sentences=None):
    out = [{"step": "point", "idx": i, "value": v} for i, v in enumerate(points)]
    out.append({"step": "unsupported", "value": unsupported, "sentences": sentences or []})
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


def test_faithful_references_and_refusal() -> None:
    assert qg.compute(False, 1, _answers(["covered"], "no"))["faithful"] is True
    r = qg.compute(False, 1, _answers(["covered"], "yes", sentences=["Câu thêm."]))
    assert r["faithful"] is False and r["unsupported_sentences"] == ["Câu thêm."]
    assert r["correctness"] == "correct"  # an unsupported claim is not a wrong point
    assert qg.compute(False, 1, _answers(["covered"], "unsure"))["faithful"] is None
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
    assert qg.next_step(False, 2, a) == ("unsupported", None)
    a.append({"step": "unsupported", "value": "no"})
    assert qg.next_step(False, 2, a) == ("references", None)


def test_saved_at_once_back_and_restart(tmp_path) -> None:
    g = qg.QuizGrades(tmp_path, clock=lambda: T0)
    assert g.answer("x", False, 1, "point", "covered", idx=0) is None
    saved = json.loads(qg.path_of(tmp_path).read_text(encoding="utf-8"))
    assert saved["items"]["x"]["answers"][0]["value"] == "covered"  # on disk already
    g.answer("x", False, 1, "unsupported", "no")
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


def test_unsupported_yes_needs_a_sentence_and_values_are_checked(tmp_path) -> None:
    g = qg.QuizGrades(tmp_path)
    g.answer("x", False, 0, "unsupported", "unsure")
    with pytest.raises(qg.QuizError):
        g.answer("x", False, 0, "references", "maybe")
    g2 = qg.QuizGrades(tmp_path / "other")
    with pytest.raises(qg.QuizError, match="Chọn ít nhất một câu"):
        g2.answer("y", False, 0, "unsupported", "yes")


def test_split_sentences() -> None:
    assert qg.split_sentences("Câu một. Câu hai; câu ba\nDòng hai") == [
        "Câu một.",
        "Câu hai;",
        "câu ba",
        "Dòng hai",
    ]
