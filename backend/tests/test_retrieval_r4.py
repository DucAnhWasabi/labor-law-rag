"""R4: dense top 10/15/20 reranked (full precision and int8); choice rule fixed before
the run (p95 <= 3 s and MRR above R0 with a paired CI above 0, else R0)."""

import pytest

from app.evaluation import retrieval_r4 as r4
from app.evaluation.dataset import EvalItem
from app.providers.hf_reranker import BgeReranker


def _item(i: str, gold: str) -> EvalItem:
    return EvalItem(i, "q", "direct", [gold], "r", "dev", True)


def _rows(n: int, r4_first: bool, rerank_ms: float) -> tuple[list[EvalItem], dict]:
    """n questions; R0 has the gold at rank 2, R4 configs at rank 1 if r4_first."""
    items, rows = [], {}
    for k in range(n):
        gold = f"g{k}"
        items.append(_item(f"q{k}", gold))
        r0 = ["x", gold, "y"]
        rankings = {"R0": r0}
        timing = {"embed_ms": 100.0, "dense_ms": 10.0}
        for c in r4.R4_CONFIGS:
            rankings[c] = [gold, "x", "y"] if r4_first else r0
            timing[f"rerank_{c}_ms"] = rerank_ms
        rows[f"q{k}"] = {"rankings": rankings, "timing": timing}
    return items, rows


def test_configs_and_stages() -> None:
    assert r4.R4_CONFIGS == ("R4-10", "R4-15", "R4-20", "R4-10-int8", "R4-15-int8", "R4-20-int8")
    assert r4.stages("R0") == ("embed_ms", "dense_ms")
    assert r4.stages("R4-15-int8") == ("embed_ms", "dense_ms", "rerank_R4-15-int8_ms")


def test_rule_picks_a_fast_better_config() -> None:
    items, rows = _rows(10, r4_first=True, rerank_ms=500.0)
    rows["q0"]["timing"]["rerank_R4-20_ms"] = 9000.0  # R4-20 too slow at p95
    res = r4.compute(items, rows)
    assert res["vs_r0"]["R4-10"]["mrr"]["mean"] == pytest.approx(0.5)
    assert res["summary"]["R4-10"]["latency_ms"]["p95"] == pytest.approx(610.0)
    assert res["rule"]["reasons"]["R4-20"] == {"p95_ok": False, "mrr_ci_above_0": True}
    assert "R4-20" not in res["rule"]["qualified"]
    assert res["rule"]["choice"] in res["rule"]["qualified"]
    assert res["recall5_vs_r0_recall8"]["R4-10"]["mean"] == 0.0
    assert res["flips"]["R4-10"]["hit@1"]["miss_to_hit"] == [f"q{k}" for k in range(10)]


def test_rule_keeps_r0_when_nothing_qualifies() -> None:
    items, rows = _rows(10, r4_first=False, rerank_ms=500.0)  # no gain
    assert r4.compute(items, rows)["rule"]["choice"] == "R0"
    items, rows = _rows(10, r4_first=True, rerank_ms=5000.0)  # gain, but too slow
    res = r4.compute(items, rows)
    assert res["rule"] == {
        "choice": "R0",
        "qualified": [],
        "reasons": {c: {"p95_ok": False, "mrr_ci_above_0": True} for c in r4.R4_CONFIGS},
    }


def test_rank_one_reranks_the_dense_top_n() -> None:
    dense = [f"d{k}" for k in range(25)]
    seen = []

    def rerank(q, ids):
        seen.append(len(ids))
        return list(reversed(ids))

    rankings, timing = r4.rank_one(
        "q",
        embed=lambda q: [0.0],
        dense=lambda v, k: dense[:k],
        rerankers={"": rerank, "int8": rerank},
    )
    assert seen == [10, 15, 20, 10, 15, 20]
    assert rankings["R0"] == dense[:8]
    assert rankings["R4-15"] == list(reversed(dense[:15]))[:8]
    assert set(timing) == {"embed_ms", "dense_ms", *(f"rerank_{c}_ms" for c in r4.R4_CONFIGS)}


def test_test_split_refused() -> None:
    assert r4.main(["--split", "test"]) == 1


def test_reranker_quantize_value_checked() -> None:
    with pytest.raises(ValueError, match="int8"):
        BgeReranker(model="m", revision="abc", quantize="int4")
