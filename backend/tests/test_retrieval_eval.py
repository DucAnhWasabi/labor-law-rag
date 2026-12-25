"""Stage 3C: BM25 with word segmentation, RRF, and the retrieval experiment's maths."""

import math

import pytest

from app.evaluation import retrieval_eval as re_
from app.evaluation.dataset import EvalItem
from app.rag.hybrid import rrf
from app.rag.lexical import BM25Index, words


def test_words_keep_segmented_words_and_drop_punctuation() -> None:
    assert words("Người lao_động được nghỉ_việc , theo khoản 1 .") == [
        "người",
        "lao_động",
        "được",
        "nghỉ_việc",
        "theo",
        "khoản",
        "1",
    ]


def test_pyvi_joins_syllables_of_a_word() -> None:
    pytest.importorskip("pyvi")
    from app.rag.lexical import pyvi_tokenizer

    toks = pyvi_tokenizer()("Người sử dụng lao động phải báo trước")
    assert "lao_động" in toks and "người" in toks


def test_bm25_hand_computed() -> None:
    idx = BM25Index([["a", "b"], ["a"], ["c", "c", "d"]], k1=1.2, b=0.75)
    avgdl = 2.0
    idf_b = math.log(1 + (3 - 1 + 0.5) / (1 + 0.5))
    norm = 1.2 * (1 - 0.75 + 0.75 * 2 / avgdl)
    assert idx.scores(["b"])[0] == pytest.approx(idf_b * 1 * 2.2 / (1 + norm))
    assert idx.scores(["b"])[1:] == [0.0, 0.0]
    s = idx.scores(["a", "a"])  # a repeated query term counts once
    assert s == idx.scores(["a"]) and s[1] > s[0] > 0  # the shorter document wins
    assert idx.scores(["zzz"]) == [0.0, 0.0, 0.0]


def test_rrf() -> None:
    fused = rrf([["x", "y", "z"], ["y", "w"]], k=60)
    assert [d for d, _ in fused] == ["y", "x", "w", "z"]
    assert fused[0][1] == pytest.approx(1 / 62 + 1 / 61)
    # a tie on score: the better best rank wins, then the id
    assert [d for d, _ in rrf([["a", "b"], ["b", "a"]])] == ["a", "b"]


def _item(i, gold):
    return EvalItem(i, "q", "direct", gold, "ref", "dev", True)


def test_paired_diff_and_flips() -> None:
    d = re_.paired_diff([1, 1, 0, 1], [0, 1, 1, 1], n_boot=2000)
    assert d["mean"] == 0 and d["n"] == 4 and d["ci95"][0] < 0 < d["ci95"][1]
    same = re_.paired_diff([1, 0], [1, 0], n_boot=100)
    assert same == {"mean": 0.0, "ci95": [0.0, 0.0], "n": 2}
    assert re_.flips(["a", "b", "c"], [1, 0, 1], [0, 1, 1]) == {
        "miss_to_hit": ["a"],
        "hit_to_miss": ["b"],
    }


def test_compute_pairs_and_best_rule() -> None:
    items = [
        _item("a", ["g1"]),
        _item("b", ["g2", "g3"]),
        EvalItem("n", "q", "off_topic", [], "-", "dev", True),
    ]
    rk = {
        "a": {"R0": ["g1"], "R1": ["x"], "R2": ["g1"], "R3": ["g1"]},
        "b": {"R0": ["x", "g2"], "R1": ["g2", "g3"], "R2": ["g2", "g3"], "R3": ["g3", "g2"]},
    }
    timing = {"embed_ms": 10, "dense_ms": 2, "bm25_ms": 1, "fuse_ms": 0.1, "rerank_ms": 500}
    rows = {i: {"rankings": r, "timing": timing} for i, r in rk.items()}
    res = re_.compute(items, rows)
    assert res["n_questions"] == 2  # refusal items have no gold: not scored
    s = res["summary"]
    assert s["R0"]["recall@8"]["mean"] == 0.75 and s["R0"]["mrr"]["mean"] == 0.75
    assert s["R1"]["hit@1"]["mean"] == 0.5
    assert s["R3"]["latency_ms"]["p50"] == pytest.approx(513.1)
    assert res["pairs"]["R1-R0"]["flips"]["hit@8"] == {
        "miss_to_hit": [],
        "hit_to_miss": ["a"],
    }
    assert res["pairs"]["R2-R0"]["flips"]["hit@1"]["miss_to_hit"] == ["b"]
    assert res["pairs"]["R2-R0"]["diff"]["recall@8"]["mean"] == 0.25
    # R2 and R3 tie on Recall@8 and MRR: the faster one wins
    assert res["best"] == "R2"


def test_rank_one_cuts_each_ranking_and_times_stages() -> None:
    dense = [f"d{i}" for i in range(60)]
    lex = ["L1", "d5"]
    rankings, t = re_.rank_one(
        "q",
        embed=lambda q: [1.0],
        dense=lambda v, k: dense[:k],
        lexical=lambda q, k: lex[:k],
        rerank=lambda q, ids: list(reversed(ids)),
    )
    assert rankings["R0"] == dense[:8] and rankings["R1"] == lex
    assert rankings["R2"][0] == "d5"  # in both lists
    fused = [d for d, _ in rrf([dense[:50], lex])]
    assert rankings["R2"] == fused[:8]
    assert rankings["R3"] == list(reversed(fused[:30]))[:8]  # the reranked pool of 30
    assert set(t) == {"embed_ms", "dense_ms", "bm25_ms", "fuse_ms", "rerank_ms"}


def test_test_split_is_refused(capsys) -> None:
    assert re_.main(["--split", "test"]) == 1
    assert "--allow-test" in capsys.readouterr().out
