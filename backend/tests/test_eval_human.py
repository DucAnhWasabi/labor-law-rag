"""Blind human grading: sampling, grade validation, agreement (hand-computed examples)."""

import json

import pytest

from app.evaluation import human


def test_cohen_kappa_hand_computed() -> None:
    # human c c p i / judge c p p i: po = 3/4; pe = (2*1 + 1*2 + 1*1)/16 = 5/16
    # kappa = (12/16 - 5/16) / (11/16) = 7/11
    a = ["correct", "correct", "partial", "incorrect"]
    b = ["correct", "partial", "partial", "incorrect"]
    assert human.cohen_kappa(a, b, human.CORRECTNESS) == pytest.approx(7 / 11)


def test_weighted_kappa_hand_computed() -> None:
    # weights |i-j|/2 on incorrect < partial < correct.
    # observed disagreement: one (correct, partial) pair = 0.5 / 4 = 1/8
    # expected: human i1 p1 c2, judge i1 p2 c1 -> (2 + 1 + 4) / 16 = 7/16
    # kappa_w = 1 - (1/8) / (7/16) = 5/7
    a = ["correct", "correct", "partial", "incorrect"]
    b = ["correct", "partial", "partial", "incorrect"]
    assert human.weighted_kappa(a, b, human.CORRECTNESS) == pytest.approx(5 / 7)


def test_kappa_undefined_when_chance_agreement_is_one() -> None:
    assert human.cohen_kappa([True, True], [True, True], human.FAITHFUL) is None
    assert human.cohen_kappa([], [], human.FAITHFUL) is None


def test_stratified_sample_is_balanced_and_fixed() -> None:
    cands = {f"d{i}": "direct" for i in range(5)}
    cands |= {f"p{i}": "paraphrase" for i in range(5)}
    cands |= {"m0": "multi_chunk", "m1": "multi_chunk"}
    s1 = human.stratified_sample(cands, 6, seed=1)
    assert s1 == human.stratified_sample(cands, 6, seed=1)
    assert sorted(cands[i] for i in s1) == ["direct"] * 2 + ["multi_chunk"] * 2 + ["paraphrase"] * 2
    assert len(human.stratified_sample(cands, 50)) == 12  # fewer candidates than n


def _record(i, t, verdict, **kw):
    judge = None
    if verdict:
        judge = {
            "correctness": verdict,
            "faithful": True,
            "references_match": "yes",
            "explanation": f"giải thích {i}",
        }
    return {
        "id": i,
        "type": t,
        "status": "ok",
        "refused": False,
        "answer": "x",
        "citations": [],
        "judge": judge,
        **kw,
    }


@pytest.fixture
def run_dir(tmp_path):
    recs = [
        _record("a", "direct", "correct"),
        _record("b", "direct", "partial"),
        _record("c", "paraphrase", "incorrect"),
        _record("r", "near_scope", None),  # refusal item: never judged
        {"id": "e", "type": "direct", "status": "error"},
    ]
    (tmp_path / "results.jsonl").write_text(
        "".join(json.dumps(r) + "\n" for r in recs), encoding="utf-8"
    )
    return tmp_path


def test_export_samples_judged_answers_only_and_hides_verdicts(run_dir) -> None:
    data = human.export(run_dir, n=20, seed=7)
    assert data["ids"] == ["a", "b", "c"] and data["candidates"] == 3
    saved = json.loads(human.sample_path(run_dir).read_text(encoding="utf-8"))
    assert set(saved) == {"run_id", "seed", "n", "candidates", "created_at", "ids"}
    with pytest.raises(human.HumanError):
        human.export(run_dir)  # never silently redraws


def test_export_can_add_refused_answers(run_dir) -> None:
    recs = (run_dir / "results.jsonl").read_text(encoding="utf-8")
    extra = {
        "id": "z",
        "type": "direct",
        "status": "ok",
        "refused": True,
        "answer": "-",
        "citations": [],
        "judge": None,
    }
    (run_dir / "results.jsonl").write_text(recs + json.dumps(extra) + "\n", encoding="utf-8")
    data = human.export(run_dir, n=20, seed=7, refusals=5)
    assert data["ids"] == ["a", "b", "c"]  # the judged sample is unchanged
    assert data["refusal_ids"] == ["z"] and data["refusal_candidates"] == 1  # only z refused


def test_save_grade_validates(run_dir) -> None:
    with pytest.raises(human.HumanError):
        human.save_grade(
            run_dir, "a", {"correctness": "maybe", "faithful": True, "references_match": "yes"}
        )
    assert not human.grades_path(run_dir).exists()


def test_agreement(run_dir) -> None:
    human.export(run_dir, n=20, seed=7)
    g = {"faithful": True, "references_match": "yes"}
    human.save_grade(run_dir, "a", {**g, "correctness": "correct"}, now="t")
    human.save_grade(run_dir, "b", {**g, "correctness": "correct", "note": "đủ ý"}, now="t")
    result = human.agreement(run_dir)
    assert result["n_graded"] == 2 and result["missing"] == ["c"]
    assert result["correctness"]["agree"] == 1 and result["correctness"]["percent"] == 0.5
    assert result["faithful"]["percent"] == 1.0 and result["faithful"]["kappa"] is None
    assert result["correctness"]["confusion_human_x_judge"]["correct"]["partial"] == 1
    (d,) = result["disagreements"]
    assert d["id"] == "b" and d["correctness"] == {"human": "correct", "judge": "partial"}
    assert d["human_note"] == "đủ ý" and d["judge_explanation"] == "giải thích b"
    assert "| correctness | 1/2 | 50% |" in human.to_markdown(result, "run")


def test_agreement_from_the_quiz_page_leaves_unsure_out(run_dir) -> None:
    """quiz_grades.json (mode B): an "unsure" step 2 (faithful None) is left out of the
    faithful agreement only; correctness and references still count the item."""
    from app.evaluation import quiz_grade as qg

    human.export(run_dir, n=20, seed=7)
    g = qg.QuizGrades(run_dir)
    for item_id, extra, sentences in (("a", "unsure", None), ("b", "wrong", ["x"])):
        g.answer(item_id, False, 1, "point", "covered", idx=0)
        g.answer(
            item_id, False, 1, "extra", extra, **({"sentences": sentences} if sentences else {})
        )
        g.answer(item_id, False, 1, "references", "yes")
    result = human.agreement(run_dir, source="quiz")
    assert result["source"] == "quiz" and result["n_graded"] == 2
    assert result["correctness"]["n"] == 2 and result["correctness"]["agree"] == 1
    assert result["faithful"]["n"] == 1 and result["faithful"]["undecided"] == ["a"]
    assert result["faithful"]["agree"] == 0  # b: human unfaithful, judge faithful
    # a agrees on everything decided: undecided faithful is never a disagreement
    assert [d["id"] for d in result["disagreements"]] == ["b"]
    md = human.to_markdown(result, "run")
    assert "--source quiz" in md and "| faithful | 0/1 | 0% |" in md
