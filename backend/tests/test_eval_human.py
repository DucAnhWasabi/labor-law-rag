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
    faithful agreement only; correctness still counts the item. Quiz format 2 has no
    references question, so references_match is not compared."""
    from app.evaluation import quiz_grade as qg

    human.export(run_dir, n=20, seed=7)
    g = qg.QuizGrades(run_dir)
    for item_id, extra, sentences in (("a", "unsure", None), ("b", "wrong", ["x"])):
        g.answer(item_id, False, 1, "point", "covered", idx=0, sentence=0)
        g.answer(
            item_id, False, 1, "extra", extra, **({"sentences": sentences} if sentences else {})
        )
    result = human.agreement(run_dir, source="quiz")
    assert result["source"] == "quiz" and result["n_graded"] == 2
    assert result["criteria"] == ["correctness", "faithful"]
    assert "references_match" not in result
    assert result["correctness"]["n"] == 2 and result["correctness"]["agree"] == 1
    assert result["faithful"]["n"] == 1 and result["faithful"]["undecided"] == ["a"]
    assert result["faithful"]["agree"] == 0  # b: human unfaithful, judge faithful
    # a agrees on everything decided: undecided faithful is never a disagreement
    assert [d["id"] for d in result["disagreements"]] == ["b"]
    md = human.to_markdown(result, "run")
    assert "--source quiz" in md and "| faithful | 0/1 | 0% |" in md
    assert "references_match" not in md


def test_invalid_quiz_grades_are_never_used(run_dir) -> None:
    from app.evaluation import quiz_grade as qg

    human.export(run_dir, n=20, seed=7)
    g = qg.QuizGrades(run_dir)
    g.answer("a", False, 1, "point", "covered", idx=0, sentence=0)
    g.answer("a", False, 1, "extra", "no")
    qg.mark_invalid(run_dir, "all option 1 in 3 minutes")
    with pytest.raises(human.HumanError, match="marked invalid"):
        human.quiz_grades(run_dir)
    with pytest.raises(human.HumanError, match="marked invalid"):
        human.agreement(run_dir, source="quiz")


def _old_run(tmp_path, ids):
    old = tmp_path / "old"
    (old / "human").mkdir(parents=True)
    (old / "human" / "sample.json").write_text(json.dumps({"ids": ids}), encoding="utf-8")
    return old


def test_export_mixed_old_new_and_answered_refusals(tmp_path) -> None:
    run = tmp_path / "new"
    run.mkdir()
    recs = [_record(f"d{n}", "direct", "correct") for n in range(6)]
    recs += [_record(f"p{n}", "paraphrase", "partial") for n in range(6)]
    recs.append(_record("nsc", "near_scope", None))  # answered, should have been refused
    recs.append({**_record("off", "off_topic", None), "refused": True})  # refused: not drawn
    (run / "results.jsonl").write_text("".join(json.dumps(r) + "\n" for r in recs), "utf-8")
    graded = {"d0", "d1", "d2", "p0", "p1", "p2"}
    old = _old_run(tmp_path, sorted(graded))
    data = human.export_mixed(run, old, n=8, n_old=4, seed=7)
    assert len(data["old_ids"]) == 4 and set(data["old_ids"]) <= graded
    assert data["answered_refusal_ids"] == ["nsc"]
    assert "nsc" in data["new_ids"] and len(data["new_ids"]) == 4
    assert not set(data["new_ids"]) & graded  # never graded before
    assert data["ids"] == sorted(data["old_ids"] + data["new_ids"]) and data["n"] == 8
    with pytest.raises(human.HumanError):
        human.export_mixed(run, old, n=8, n_old=4, seed=7)  # never silently redraws
    other = tmp_path / "other"
    other.mkdir()
    (other / "results.jsonl").write_text((run / "results.jsonl").read_text("utf-8"), "utf-8")
    with pytest.raises(human.HumanError, match="only 6"):
        human.export_mixed(other, old, n=20, n_old=7)


def test_quiz_agreement_leaves_answered_refusal_items_out(run_dir) -> None:
    (run_dir / "human").mkdir()
    human.sample_path(run_dir).write_text(json.dumps({"ids": ["a", "r"]}), "utf-8")
    (run_dir / "human" / "quiz_grades.json").write_text(
        json.dumps(
            {
                "items": {
                    "a": {
                        "result": {
                            "refused": False,
                            "correctness": "correct",
                            "faithful": True,
                            "references_match": "yes",
                        }
                    },
                    "r": {"result": {"refused": False, "near_scope": True, "near_answer": "ok"}},
                }
            }
        ),
        "utf-8",
    )
    assert set(human.quiz_grades(run_dir)) == {"a"}
    result = human.agreement(run_dir, source="quiz")
    assert result["n_graded"] == 1 and result["correctness"]["agree"] == 1


def test_groups_of_a_mixed_sample_leave_answered_refusals_out(tmp_path) -> None:
    (tmp_path / "human").mkdir()
    human.sample_path(tmp_path).write_text(
        json.dumps(
            {
                "ids": ["a", "b", "c", "n"],
                "old_ids": ["a"],
                "new_ids": ["b", "c", "n"],
                "answered_refusal_ids": ["n"],
            }
        ),
        "utf-8",
    )
    assert human.groups(tmp_path) == {
        "all": ["a", "b", "c"],
        "graded before": ["a"],
        "never graded": ["b", "c"],
    }


def test_agreement_on_a_subset_with_details(run_dir) -> None:
    (run_dir / "human").mkdir()
    human.sample_path(run_dir).write_text(json.dumps({"ids": ["a", "b"]}), "utf-8")
    res = {"refused": False, "faithful": True, "references_match": "yes", "points": ["covered"]}
    (run_dir / "human" / "quiz_grades.json").write_text(
        json.dumps(
            {
                "items": {
                    "a": {"result": {**res, "correctness": "correct"}},
                    "b": {"result": {**res, "correctness": "correct", "extra": "no"}},
                }
            }
        ),
        "utf-8",
    )
    only_b = human.agreement(run_dir, "quiz", ["b"])
    assert only_b["n_graded"] == 1 and only_b["ids"] == ["b"]
    d = only_b["disagreements"][0]  # judge said partial for b
    assert d["id"] == "b" and d["human_detail"]["points"] == ["covered"]
    md = human.to_markdown(only_b, "r", {"b": "Câu hỏi b?"}, "never graded")
    assert "question: Câu hỏi b?" in md and "(never graded)" in md


def test_export_blind_mixes_without_saying_how(tmp_path) -> None:
    run = tmp_path / "g1"
    run.mkdir()
    recs = [_record(f"d{n}", "direct", "correct") for n in range(6)]
    recs += [_record(f"p{n}", "paraphrase", "partial") for n in range(6)]
    recs += [_record(f"n{n}", "near_scope", None) for n in range(3)]  # answered
    recs += [{**_record(f"r{n}", "near_scope", None), "refused": True} for n in range(5)]
    (run / "results.jsonl").write_text("".join(json.dumps(r) + "\n" for r in recs), "utf-8")
    data = human.export_blind(run, n_answer=8, n_near=4, seed=11)
    ids = data["ids"]
    assert len(ids) == 12 and len(set(ids)) == 12
    answerable = [i for i in ids if i[0] in "dp"]
    near = [i for i in ids if i[0] in "nr"]
    assert len(answerable) == 8 and len(near) == 4
    good = sum(i.startswith("d") for i in answerable)
    assert 2 <= good <= 6  # both kinds present
    saved = json.loads(human.sample_path(run).read_text("utf-8"))
    assert set(saved) == {"run_id", "seed", "n", "created_at", "ids"}  # no counts, no verdicts
    with pytest.raises(human.HumanError):
        human.export_blind(run)


def test_export_by_type_reads_no_judge_and_takes_every_answered_near(tmp_path) -> None:
    run = tmp_path / "test-run"
    run.mkdir()
    recs = [_record(f"d{n}", "direct", None) for n in range(6)]  # not judged at all
    recs += [_record(f"p{n}", "paraphrase", None) for n in range(6)]
    recs += [{**_record(f"m{n}", "multi_chunk", None), "refused": n == 0} for n in range(6)]
    recs += [_record(f"n{n}", "near_scope", None) for n in range(3)]  # answered
    recs += [{**_record(f"r{n}", "near_scope", None), "refused": True} for n in range(5)]
    recs += [_record("o0", "off_topic", None)]
    (run / "results.jsonl").write_text("".join(json.dumps(r) + "\n" for r in recs), "utf-8")
    data = human.export_by_type(run, n_answer=12, seed=5)
    ids = data["ids"]
    assert len(ids) == 15 and len(set(ids)) == 15
    assert {i for i in ids if i[0] in "nro"} == {"n0", "n1", "n2"}
    for prefix in "dpm":
        assert sum(i.startswith(prefix) for i in ids) == 4  # stratified by type
    with pytest.raises(human.HumanError):
        human.export_by_type(run)
