"""Reciprocal rank fusion of several rankings (R2, ADR 0013).

score(d) = sum over the rankings that hold d of 1 / (k + rank(d)), with k = 60 (the
value of the original RRF paper, not tuned here). Scores only use ranks, so dense
cosine and BM25 scores never have to be put on one scale.
"""

from __future__ import annotations

from collections.abc import Sequence

RRF_K = 60


def rrf(rankings: Sequence[Sequence[str]], k: int = RRF_K) -> list[tuple[str, float]]:
    """Fused ranking, best first. Ties: the better best rank wins, then the id."""
    score: dict[str, float] = {}
    best: dict[str, int] = {}
    for ranking in rankings:
        for r, doc in enumerate(ranking, 1):
            score[doc] = score.get(doc, 0.0) + 1.0 / (k + r)
            best[doc] = min(best.get(doc, r), r)
    return sorted(score.items(), key=lambda t: (-t[1], best[t[0]], t[0]))
