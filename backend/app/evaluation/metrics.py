"""Metric functions. Each returns a per-question value; `None` means "not defined
for this question" and is left out of the mean (never counted as 0).

Retrieval (answerable types only; `ranked` = chunk ids of the top-k, best first):
    hit_at_k        1 if any gold chunk is in the top k, else 0
    recall_at_k     share of the gold chunks found in the top k
    reciprocal_rank 1 / rank of the first gold chunk in `ranked` (0 if absent)

Answers:
    citation_precision  share of the cited chunks that are gold or acceptable
                        (None if nothing cited)
    citation_recall     share of the gold chunks that are cited (acceptable chunks
                        neither help nor hurt)
    refusal             1 if the system refused (rate of correct refusals on
                        near_scope / off_topic, of false refusals on answerable types)
    ref_grounded        share of the Điều/Khoản written in the answer text that point
                        at a cited chunk (None if the text names none)

Aggregation: mean with a percentile bootstrap 95% confidence interval.
"""

from __future__ import annotations

import random
from collections.abc import Sequence
from dataclasses import dataclass

from app.evaluation.refs import find_refs, ref_grounded

CORRECTNESS_SCORE = {"correct": 1.0, "partial": 0.5, "incorrect": 0.0}


def hit_at_k(ranked: Sequence[str], gold: Sequence[str], k: int) -> float:
    if not gold:
        raise ValueError("hit@k needs gold chunks")
    return 1.0 if set(ranked[:k]) & set(gold) else 0.0


def recall_at_k(ranked: Sequence[str], gold: Sequence[str], k: int) -> float:
    if not gold:
        raise ValueError("recall@k needs gold chunks")
    g = set(gold)
    return len(set(ranked[:k]) & g) / len(g)


def reciprocal_rank(ranked: Sequence[str], gold: Sequence[str]) -> float:
    if not gold:
        raise ValueError("MRR needs gold chunks")
    g = set(gold)
    for i, cid in enumerate(ranked, 1):
        if cid in g:
            return 1.0 / i
    return 0.0


def citation_precision(
    cited: Sequence[str], gold: Sequence[str], acceptable: Sequence[str] = ()
) -> float | None:
    c = set(cited)
    if not c:
        return None
    return len(c & (set(gold) | set(acceptable))) / len(c)


def citation_recall(cited: Sequence[str], gold: Sequence[str]) -> float:
    if not gold:
        raise ValueError("citation recall needs gold chunks")
    g = set(gold)
    return len(set(cited) & g) / len(g)


def ref_grounded_rate(answer: str, cited: Sequence[str]) -> float | None:
    refs = find_refs(answer)
    if not refs:
        return None
    return sum(ref_grounded(r, list(cited)) for r in refs) / len(refs)


@dataclass(frozen=True)
class Estimate:
    mean: float | None
    lo: float | None  # bootstrap 95% CI
    hi: float | None
    n: int  # questions with a defined value

    def as_dict(self) -> dict:
        return {"mean": self.mean, "ci95": [self.lo, self.hi], "n": self.n}


def bootstrap_ci(
    values: Sequence[float | None],
    *,
    n_boot: int = 10_000,
    seed: int = 20261224,
    alpha: float = 0.05,
) -> Estimate:
    """Mean of the defined values and its percentile bootstrap CI (resampling
    questions with replacement). n=0 -> all None; n=1 -> CI collapses to the value."""
    xs = [float(v) for v in values if v is not None]
    n = len(xs)
    if n == 0:
        return Estimate(None, None, None, 0)
    mean = sum(xs) / n
    rng = random.Random(seed)
    means = sorted(sum(rng.choices(xs, k=n)) / n for _ in range(n_boot))
    lo = means[int((alpha / 2) * n_boot)]
    hi = means[min(n_boot - 1, int((1 - alpha / 2) * n_boot))]
    return Estimate(mean, lo, hi, n)


def percentile(values: Sequence[float], q: float) -> float | None:
    """Nearest-rank percentile (q in 0..100)."""
    xs = sorted(values)
    if not xs:
        return None
    rank = max(1, -(-len(xs) * q // 100))  # ceil(len * q / 100)
    return xs[int(rank) - 1]
