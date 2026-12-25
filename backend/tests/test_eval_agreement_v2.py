"""agreement_v2: user vs judge per point (incomplete counted as missing), per answer and
near_scope class; disagreements listed verbatim. quiz_audit round 2: clicked positions
rebuilt from the shuffle seeds."""

import json

from app.evaluation import agreement_v2 as ag
from app.evaluation import near_judge
from app.evaluation import quiz_audit as qa
from app.evaluation import quiz_grade as qg
from app.evaluation import quiz_web as qw
from app.evaluation.dataset import EvalItem

COMMON = dict(split="dev", verified=True, points_verified_by="human", schema=2)
ANSWER = "Không quá 60 ngày. Phải ghi trong hợp đồng."


def _run(tmp_path):
    items = {
        "a": EvalItem(
            "a",
            "Thử việc?",
            "direct",
            ["d25-k2"],
            "ref",
            required_points=["Không quá 60 ngày", "Một lần"],
            **COMMON,
        ),
        "n": EvalItem("n", "Lương vùng?", "near_scope", [], "Từ chối.", "dev", True, schema=2),
    }
    run = tmp_path / "r"
    (run / "human").mkdir(parents=True)
    judge = {
        "correctness": "correct",
        "faithful": True,
        "points": [
            {"index": 1, "status": "covered", "note": "câu 1"},
            {"index": 2, "status": "covered", "note": "không có"},
        ],
        "extra_claims": [],
        "explanation": "đủ",
    }
    recs = [
        {
            "id": "a",
            "type": "direct",
            "status": "ok",
            "refused": False,
            "answer": ANSWER,
            "judge": judge,
        },
        {
            "id": "n",
            "type": "near_scope",
            "status": "ok",
            "refused": False,
            "answer": "Bộ luật không quy định.",
            "judge": None,
        },
    ]
    (run / "results.jsonl").write_text("".join(json.dumps(r) + "\n" for r in recs), "utf-8")
    (run / "human" / "sample.json").write_text(json.dumps({"ids": ["a", "n"]}), "utf-8")
    near = {
        "n": {
            "label": "not_specified",
            "explanation": "ok",
            "answer_sha256": near_judge.sha("Bộ luật không quy định."),
        }
    }
    near_judge._save(run, near)
    g = qg.QuizGrades(run)
    pts = items["a"].required_points
    g.answer("a", False, 2, "point", "covered", idx=0, sentence=0, points=pts)
    g.answer("a", False, 2, "point", "incomplete", idx=1, sentence=1, points=pts)
    g.answer("a", False, 2, "extra", "no", points=pts)
    g.answer("n", False, 0, "near", "unsafe", near=True)
    return run, items


def test_agreement_levels_and_verbatim_disagreements(tmp_path) -> None:
    run, items = _run(tmp_path)
    a = ag.compute(run, items)
    assert a["problems"] == []
    assert (a["points"]["n"], a["points"]["agree"]) == (2, 1)
    assert a["points"]["table_human_x_judge"]["incomplete"]["covered"] == 1
    assert (a["correctness"]["n"], a["correctness"]["agree"]) == (1, 0)  # partial vs correct
    assert (a["near_scope"]["n"], a["near_scope"]["agree"]) == (1, 0)
    md = ag.to_markdown(a)
    assert "**a point 2**: user **incomplete**, judge **covered**" in md
    assert "> Phải ghi trong hợp đồng." in md  # the clicked sentence, verbatim
    assert "**n**: user **unsafe**, judge **not_specified**" in md
    assert "> Bộ luật không quy định." in md


def test_points_graded_against_other_lists_are_left_out(tmp_path) -> None:
    run, items = _run(tmp_path)
    items["a"] = EvalItem(**{**items["a"].__dict__, "required_points": ["Khác", "Một lần"]})
    a = ag.compute(run, items)
    assert a["points"]["n"] == 0 and "other points" in a["problems"][0]


def test_positions_are_rebuilt_from_the_seeds() -> None:
    order = [v for v, _ in qw.shuffled(qw.POINT_CHOICES, "A:x:1:point:0:p")]
    review = {
        "x": {
            "points_review": {
                "snapshot": {"confirm": True},
                "history": [{}],
                "log": [{"kind": "point", "idx": 0, "choice": order[2]}, {"kind": "confirm"}],
            }
        }
    }
    pos = qa.positions_a(review)
    assert pos["point"] == {3: 1}
    k = [v for v, _ in qw.shuffled(qw.CONFIRM_CHOICES, "A:x:1:confirm:None:k")].index("ok") + 1
    assert pos["confirm"] == {k: 1}
    quiz = {"items": {"a": {"answers": [{"step": "extra", "value": "no"}]}}}
    e = [v for v, _ in qw.shuffled(qw.EXTRA_CHOICES, "r:a:extra:None")].index("no") + 1
    assert qa.positions_b(quiz, "r") == {"extra": {e: 1}}
