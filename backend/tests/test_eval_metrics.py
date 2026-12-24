"""Eval metrics, checked against values computed by hand (in the comments)."""

import pytest

from app.evaluation import metrics as m
from app.evaluation import report
from app.evaluation.dataset import EvalItem

RANKED = ["a", "b", "c", "d", "e", "f", "g", "h"]


def test_hit_at_k() -> None:
    # first gold "c" is at rank 3: miss at k=1, hit from k=3 on
    assert m.hit_at_k(RANKED, ["c"], 1) == 0.0
    assert m.hit_at_k(RANKED, ["c"], 3) == 1.0
    assert m.hit_at_k(RANKED, ["x"], 8) == 0.0


def test_recall_at_k() -> None:
    # gold {b, e, x}: top-3 holds b -> 1/3; top-5 holds b, e -> 2/3; x is never found
    assert m.recall_at_k(RANKED, ["b", "e", "x"], 3) == pytest.approx(1 / 3)
    assert m.recall_at_k(RANKED, ["b", "e", "x"], 5) == pytest.approx(2 / 3)
    assert m.recall_at_k(RANKED, ["b", "e", "x"], 8) == pytest.approx(2 / 3)


def test_reciprocal_rank() -> None:
    assert m.reciprocal_rank(RANKED, ["c", "e"]) == pytest.approx(1 / 3)  # first gold: rank 3
    assert m.reciprocal_rank(RANKED, ["a"]) == 1.0
    assert m.reciprocal_rank(RANKED, ["z"]) == 0.0
    # MRR over three questions: (1/3 + 1 + 0) / 3 = 4/9
    rr = [m.reciprocal_rank(RANKED, g) for g in (["c"], ["a"], ["z"])]
    assert sum(rr) / 3 == pytest.approx(4 / 9)


def test_retrieval_metrics_need_gold() -> None:
    with pytest.raises(ValueError):
        m.hit_at_k(RANKED, [], 1)


def test_citation_precision_and_recall() -> None:
    # cited {a, b, c, d}, gold {a, c, x}: 2 of 4 cited are gold; 2 of 3 gold are cited
    assert m.citation_precision(["a", "b", "c", "d"], ["a", "c", "x"]) == 0.5
    assert m.citation_recall(["a", "b", "c", "d"], ["a", "c", "x"]) == pytest.approx(2 / 3)
    # nothing cited: precision undefined (not 0), recall 0
    assert m.citation_precision([], ["a"]) is None
    assert m.citation_recall([], ["a"]) == 0.0
    # duplicates count once
    assert m.citation_precision(["a", "a"], ["a"]) == 1.0


def test_acceptable_chunks_count_for_precision_only() -> None:
    # gold {a}, acceptable {b}
    # cited {a, b}: precision 2/2 = 1 (b is acceptable); recall 1/1 = 1
    assert m.citation_precision(["a", "b"], ["a"], ["b"]) == 1.0
    assert m.citation_recall(["a", "b"], ["a"]) == 1.0
    # cited {a, b, c}: c is neither -> precision 2/3
    assert m.citation_precision(["a", "b", "c"], ["a"], ["b"]) == pytest.approx(2 / 3)
    # cited {a} only: leaving out acceptable b costs nothing
    assert m.citation_precision(["a"], ["a"], ["b"]) == 1.0
    assert m.citation_recall(["a"], ["a"]) == 1.0
    # cited {b} only: precise, but the gold a is missing -> recall 0
    assert m.citation_precision(["b"], ["a"], ["b"]) == 1.0
    assert m.citation_recall(["b"], ["a"]) == 0.0


def test_report_retrieval_ignores_acceptable_chunks() -> None:
    item = _item("d1", "direct", ["g"])
    item.acceptable_chunks = ["ok"]
    # acceptable "ok" at rank 1, gold "g" at rank 2; cited both
    r = report.compute([item], [_rec("d1", cited=["ok", "g"], ranked=["ok", "g"])], "dev")
    o = r["overall"]
    assert o["hit@1"]["mean"] == 0.0 and o["mrr"]["mean"] == 0.5  # retrieval: gold only
    assert o["citation_precision"]["mean"] == 1.0 and o["citation_recall"]["mean"] == 1.0
    # without the acceptable entry, the same answer has precision 1/2
    item.acceptable_chunks = []
    r = report.compute([item], [_rec("d1", cited=["ok", "g"], ranked=["ok", "g"])], "dev")
    assert r["overall"]["citation_precision"]["mean"] == 0.5


def test_ref_grounded_rate() -> None:
    text = "Theo khoản 1 Điều 35 và Điều 36, ... còn khoản 2 Điều 99 thì ..."
    # khoản 1 Điều 35 cited; Điều 36 matches cited d36-k2; khoản 2 Điều 99 not cited -> 2/3
    assert m.ref_grounded_rate(text, ["d35-k1", "d36-k2"]) == pytest.approx(2 / 3)
    assert m.ref_grounded_rate("Không nhắc số điều nào.", ["d35-k1"]) is None


def test_bootstrap_ci() -> None:
    e = m.bootstrap_ci([1, 1, 1, 1])
    assert (e.mean, e.lo, e.hi, e.n) == (1.0, 1.0, 1.0, 4)
    # None values are left out, not counted as 0: mean of [1, 0] = 0.5
    e = m.bootstrap_ci([1, None, 0])
    assert e.n == 2 and e.mean == 0.5 and 0.0 <= e.lo <= 0.5 <= e.hi <= 1.0
    assert m.bootstrap_ci([None]).mean is None
    single = m.bootstrap_ci([0.25])
    assert (single.lo, single.hi) == (0.25, 0.25)
    # fixed seed: reproducible
    assert m.bootstrap_ci([0, 1, 1, 0, 1]) == m.bootstrap_ci([0, 1, 1, 0, 1])


def test_bootstrap_ci_brackets_the_mean() -> None:
    # 7 of 10 correct: mean 0.7; a 95% CI of a proportion over 10 items is wide
    e = m.bootstrap_ci([1] * 7 + [0] * 3)
    assert e.mean == pytest.approx(0.7)
    assert 0.3 <= e.lo < 0.7 < e.hi <= 1.0


def test_percentile_nearest_rank() -> None:
    xs = [10.0, 20.0, 30.0, 40.0]
    assert m.percentile(xs, 50) == 20.0  # rank ceil(4 * 0.50) = 2
    assert m.percentile(xs, 95) == 40.0  # rank ceil(4 * 0.95) = 4
    assert m.percentile([], 50) is None


# --- report: what is scored and how -------------------------------------------------


def _item(id_, type_, gold=(), split="dev", verified=True) -> EvalItem:
    return EvalItem(id_, f"q {id_}", type_, list(gold), "ref", split, verified, "")


def _rec(
    id_,
    *,
    refused=False,
    cited=(),
    ranked=(),
    judge=None,
    cached=False,
    status="ok",
    total=1000.0,
    pacing=0.0,
    answer="",
) -> dict:
    return {
        "id": id_,
        "status": status,
        "refused": refused,
        "answer": answer,
        "citations": list(cited),
        "retrieval": [{"rank": n, "chunk_id": c} for n, c in enumerate(ranked, 1)],
        "latency_ms": {
            "embed_ms": 10.0,
            "retrieve_ms": 5.0,
            "llm_ms": total - 15.0 - pacing,
            "pacing_wait_ms": pacing,
            "total_ms": total,
        },
        "llm_usage": {"input_tokens": 100, "output_tokens": 10, "cached": cached},
        "judge": judge,
    }


JUDGE_PARTIAL = {
    "correctness": "partial",
    "faithful": True,
    "references_match": "none",
    "input_tokens": 50,
    "output_tokens": 5,
}


def test_report_compute_by_hand() -> None:
    items = [
        _item("d1", "direct", ["x1"]),
        _item("d2", "direct", ["y1", "y2"]),
        _item("n1", "near_scope"),
        _item("o1", "off_topic"),
        _item("e1", "direct", ["z"]),  # API error -> excluded
        _item("p1", "paraphrase", ["w"]),  # no record yet -> pending
        _item("u1", "direct", ["x1"], verified=False),  # unverified -> not in scope
        _item("t1", "direct", ["x1"], split="test"),  # other split -> not in scope
    ]
    records = [
        # d1: gold at rank 2, cites gold only, judged partial; pacing 400 of 1400 ms
        _rec(
            "d1",
            cited=["x1"],
            ranked=["a", "x1", "b"],
            judge=JUDGE_PARTIAL,
            total=1400.0,
            pacing=400.0,
        ),
        # d2: refused although answerable; y2 at rank 4, y1 not retrieved; cached answer
        _rec("d2", refused=True, ranked=["a", "b", "c", "y2"], cached=True),
        _rec("n1", refused=True),
        _rec("o1", refused=False, answer="x"),
        _rec("e1", status="error"),
    ]
    r = report.compute(items, records, "dev")
    c = r["counts"]
    assert c["verified_in_split"] == 6 and c["scored"] == 4
    assert c["errors_excluded"] == ["e1"] and c["pending"] == ["p1"]
    o = r["overall"]
    # hit@1: d1 0, d2 0 -> 0; hit@3: d1 1, d2 0 -> 0.5; hit@5: d1 1, d2 1 -> 1.0
    assert o["hit@1"]["mean"] == 0.0 and o["hit@3"]["mean"] == 0.5 and o["hit@5"]["mean"] == 1.0
    # recall@5: d1 1/1, d2 1/2 -> 0.75; MRR: (1/2 + 1/4) / 2 = 0.375
    assert o["recall@5"]["mean"] == 0.75 and o["mrr"]["mean"] == 0.375
    # citation precision only where something was cited (d1: 1.0); recall: (1 + 0) / 2
    assert o["citation_precision"] == {"mean": 1.0, "ci95": [1.0, 1.0], "n": 1}
    assert o["citation_recall"]["mean"] == 0.5
    # judge on answered answerable only: d1 partial -> 0.5; references "none" -> undefined
    assert o["correctness"]["mean"] == 0.5 and o["correct"]["mean"] == 0.0
    assert o["faithful"]["mean"] == 1.0 and o["references_match"]["n"] == 0
    # refusals: false refusal 1 of 2 answerable; near_scope refused; off_topic answered
    assert o["false_refusal"]["mean"] == 0.5
    assert o["correct_refusal_near_scope"]["mean"] == 1.0
    assert o["correct_refusal_off_topic"]["mean"] == 0.0
    assert r["by_type"]["direct"]["n"] == 2 and r["by_type"]["near_scope"]["n"] == 1
    assert "hit@1" not in r["by_type"]["near_scope"]  # retrieval metrics skip refusal types
    # latency: d2 is cached -> excluded; d1 counts 1400 - 400 = 1000 ms; n1, o1 1000 ms
    lat = r["latency"]
    assert lat["excluded_cached"] == 1
    assert lat["total_ms_excl_pacing"] == {"median": 1000.0, "p95": 1000.0, "n": 3}
    assert lat["pacing_wait_ms_sum"] == 400.0
    assert r["tokens"]["judge_input"] == 50
    # means: answer over the 4 scored (100 in each), judge over the 1 graded question
    mean = r["tokens"]["mean_per_question"]
    assert (mean["answer_input"], mean["n_answers"]) == (100.0, 4)
    assert (mean["judge_input"], mean["judge_output"], mean["n_judged"]) == (50.0, 5.0, 1)
    md = report.to_markdown(r, {"run_id": "t", "settings": {}})
    assert "## Summary" in md and "| MRR | 0.375" in md
    assert "| latency p50 / p95 (ms, live answers, pacing excluded) | 1000 / 1000 (n=3) |" in md
    assert "| judge tokens per graded question, mean in / out | 50.0 / 5.0 (n=1) |" in md
    assert "correct refusal, near_scope | 1.000" in md


def test_report_uses_the_last_record_per_item() -> None:
    items = [_item("d1", "direct", ["x1"])]
    records = [_rec("d1", status="error"), _rec("d1", cited=["x1"], ranked=["x1"])]
    r = report.compute(items, records, "dev")
    assert r["counts"]["scored"] == 1 and r["overall"]["hit@1"]["mean"] == 1.0
    md = report.to_markdown(r, {"run_id": "t", "settings": {}})
    assert "hit@1 | 1.000 [1.000, 1.000] (n=1)" in md


def test_required_coverage_from_judge_v2() -> None:
    v2 = {**JUDGE_PARTIAL, "required_covered": 1, "required_total": 3}
    items = [_item("d1", "direct", ["x1"]), _item("d2", "direct", ["x1"])]
    records = [
        _rec("d1", cited=["x1"], ranked=["x1"], judge=v2),
        _rec("d2", cited=["x1"], ranked=["x1"], judge=JUDGE_PARTIAL),  # v1 verdict
    ]
    o = report.compute(items, records, "dev")["overall"]
    assert o["required_coverage"]["n"] == 1 and abs(o["required_coverage"]["mean"] - 1 / 3) < 1e-9
