"""Mode B logic: the verdict is computed with the judge v2 rule, every answer is saved
at once, back removes the newest answer across items and after a restart."""

import json

import pytest

from app.evaluation import quiz_grade as qg

T0 = "2026-12-25T10:00:00+07:00"


def _answers(points, extra="no", sentences=None):
    out = [
        {"step": "point", "idx": i, "value": v, "sentence": None if v == "missing" else 0}
        for i, v in enumerate(points)
    ]
    out.append({"step": "extra", "value": extra, "sentences": sentences or []})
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


def test_no_references_question_and_refusal() -> None:
    r = qg.compute(False, 2, _answers(["covered", "missing"]))
    assert "references_match" not in r  # checked by code, not asked
    assert r["point_sentences"] == [[0], []]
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
    assert qg.next_step(False, 2, a) == ("done", None)


def test_saved_at_once_back_and_restart(tmp_path) -> None:
    g = qg.QuizGrades(tmp_path, clock=lambda: T0)
    assert g.answer("x", False, 1, "point", "covered", idx=0, sentence=2) is None
    saved = json.loads(qg.path_of(tmp_path).read_text(encoding="utf-8"))
    assert saved["version"] == 2
    assert saved["items"]["x"]["answers"][0]["value"] == "covered"  # on disk already
    assert saved["items"]["x"]["answers"][0]["sentences"] == [2]
    result = g.answer("x", False, 1, "extra", "no")
    assert result["correctness"] == "correct"
    g.answer("r", True, 0, "refusal", "yes")
    with pytest.raises(qg.QuizError):  # answering a step that is not the current one
        g.answer("x", False, 1, "extra", "no")
    restarted = qg.QuizGrades(tmp_path, clock=lambda: T0)
    n_points = {"x": 1, "r": 0}.get
    refused = {"x": False, "r": True}.get
    assert restarted.back(n_points, refused) == "r"
    assert "r" not in restarted.items
    assert restarted.back(n_points, refused) == "x"  # back across items
    assert qg.next_step(False, 1, restarted.answers("x")) == ("extra", None)
    assert restarted.items["x"]["result"] is None
    assert qg.QuizGrades(tmp_path).answers("x") == restarted.answers("x")


@pytest.mark.parametrize("value", ["unsupported", "wrong"])
def test_extra_issue_needs_a_sentence_and_values_are_checked(tmp_path, value) -> None:
    g = qg.QuizGrades(tmp_path)
    g.answer("x", False, 0, "extra", "unsure")
    with pytest.raises(qg.QuizError):
        g.answer("x", False, 0, "references", "yes")  # the step no longer exists
    g2 = qg.QuizGrades(tmp_path / "other")
    with pytest.raises(qg.QuizError, match="Chọn ít nhất một câu"):
        g2.answer("y", False, 0, "extra", value)
    with pytest.raises(qg.QuizError):
        g2.answer("y", False, 0, "extra", "yes")  # the old two-way value is gone
    done = g2.answer("y", False, 0, "extra", value, sentences=["Câu."])
    assert done["extra_sentences"] == ["Câu."]  # no references step after it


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


def test_a_point_is_a_clicked_sentence_or_not_mentioned(tmp_path) -> None:
    g = qg.QuizGrades(tmp_path, clock=lambda: T0)
    with pytest.raises(qg.QuizError, match="Chọn câu văn"):
        g.answer("x", False, 2, "point", "covered", idx=0)  # no sentence clicked
    with pytest.raises(qg.QuizError, match="Chọn câu văn"):
        g.answer("x", False, 2, "point", "wrong", idx=0, sentence=True)
    with pytest.raises(qg.QuizError, match="Không nhắc"):
        g.answer("x", False, 2, "point", "missing", idx=0, sentence=1)
    g.answer("x", False, 2, "point", "incomplete", idx=0, sentence=1)
    g.answer("x", False, 2, "point", "missing", idx=1)
    r = g.answer("x", False, 2, "extra", "no")
    assert r["points"] == ["incomplete", "missing"] and r["point_sentences"] == [[1], []]
    assert r["correctness"] == "partial"


def test_invalid_grades_are_kept_and_read_only(tmp_path) -> None:
    g = qg.QuizGrades(tmp_path, clock=lambda: T0)
    g.answer("x", False, 1, "point", "covered", idx=0, sentence=0)
    g.answer("x", False, 1, "extra", "no")
    hd = tmp_path / "human"
    (hd / "agreement_quiz.md").write_text("# Human vs judge\n", encoding="utf-8")
    (hd / "agreement_quiz.json").write_text('{"all": {}}', encoding="utf-8")
    before = json.loads(qg.path_of(tmp_path).read_text(encoding="utf-8"))["items"]
    mark = qg.mark_invalid(tmp_path, "every choice option 1", now=T0)
    assert mark == {"reason": "every choice option 1", "marked_at": T0}
    body = json.loads(qg.path_of(tmp_path).read_text(encoding="utf-8"))
    assert body["items"] == before and body["invalid"] == mark  # answers unchanged
    assert (hd / "agreement_quiz.md").read_text(encoding="utf-8").startswith("> **INVALID**")
    assert json.loads((hd / "agreement_quiz.json").read_text(encoding="utf-8"))["invalid"] == mark
    again = qg.QuizGrades(tmp_path)
    with pytest.raises(qg.QuizError, match="không dùng được"):
        again.answer("y", True, 0, "refusal", "yes")
    with pytest.raises(qg.QuizError, match="không dùng được"):
        again.back({"x": 1}.get, {"x": False}.get)
    with pytest.raises(qg.QuizError):
        qg.mark_invalid(tmp_path, "  ")


def test_format_1_files_are_read_only(tmp_path) -> None:
    p = qg.path_of(tmp_path)
    p.parent.mkdir(parents=True)
    p.write_text('{"version": 1, "items": {}}', encoding="utf-8")
    with pytest.raises(qg.QuizError, match="định dạng 1"):
        qg.QuizGrades(tmp_path).answer("r", True, 0, "refusal", "yes")


def test_a_point_may_name_several_sentences(tmp_path) -> None:
    g = qg.QuizGrades(tmp_path)
    g.answer("x", False, 1, "point", "covered", idx=0, sentences=[2, 0, 2])
    assert g.answers("x")[0]["sentences"] == [0, 2]
    with pytest.raises(qg.QuizError):
        qg.QuizGrades(tmp_path).answer("y", False, 1, "point", "covered", idx=0, sentences=[])
    r = g.answer("x", False, 1, "extra", "no")
    assert r["point_sentences"] == [[0, 2]]
    old = {"step": "point", "idx": 0, "value": "covered", "sentence": 1}
    assert qg.sentences_of(old) == [1]  # answers saved with one sentence still read


def test_correct_keeps_the_old_answer_and_the_reason(tmp_path) -> None:
    g = qg.QuizGrades(tmp_path, clock=lambda: T0)
    g.answer("nsc-14", True, 0, "refusal", "no")
    r = g.correct("nsc-14", "refusal", "yes", "xem lại: từ chối là đúng")
    assert r == {"refused": True, "refusal_correct": "yes"}
    body = json.loads(qg.path_of(tmp_path).read_text("utf-8"))
    answers = body["items"]["nsc-14"]["answers"]
    assert [a["value"] for a in answers] == ["no", "yes"]
    assert answers[1]["correction"] == {
        "replaces_seq": answers[0]["seq"],
        "previous": "no",
        "reason": "xem lại: từ chối là đúng",
    }
    assert body["items"]["nsc-14"]["result"]["refusal_correct"] == "yes"


def test_correct_refuses_without_reason_or_previous_answer(tmp_path) -> None:
    g = qg.QuizGrades(tmp_path, clock=lambda: T0)
    with pytest.raises(qg.QuizError):
        g.correct("x", "refusal", "yes", "lý do")  # nothing to correct
    g.answer("x", True, 0, "refusal", "no")
    with pytest.raises(qg.QuizError):
        g.correct("x", "refusal", "yes", " ")
    with pytest.raises(qg.QuizError):
        g.correct("x", "refusal", "no", "lý do")  # unchanged
    with pytest.raises(qg.QuizError):
        g.correct("x", "point", "covered", "lý do")
