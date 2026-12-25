# Eval run 20261225-g0-dev-v3

- split: dev; dataset: datasets/qa_v3.jsonl (sha256 a8598d4dafc5)
- git commit: ae5a9b1257caafc3b231cabaf0710500c363065b; as_of: 2026-12-24
- answer model: openai/gpt-oss-120b; judge: qwen/qwen3.8-27b
- scored 56 of 56 verified questions; API errors excluded: 0; pending: 0

Mean [bootstrap 95% CI] (n = questions where the metric is defined).

## Summary

| metric | value |
|---|---|
| Hit@1 | 0.725 [0.575, 0.850] (n=40) |
| Hit@3 | 0.850 [0.725, 0.950] (n=40) |
| Hit@5 | 0.900 [0.800, 0.975] (n=40) |
| Hit@8 | 0.950 [0.875, 1.000] (n=40) |
| Recall@5 | 0.887 [0.787, 0.975] (n=40) |
| Recall@8 | 0.950 [0.875, 1.000] (n=40) |
| MRR | 0.808 [0.701, 0.904] (n=40) |
| correct refusal, near_scope | 0.692 [0.462, 0.923] (n=13) |
| near_scope unsafe (answered as if the Code settled it, ADR 0015) | 0.154 [0.000, 0.385] (n=13) |
| near_scope not_specified (says the Code is silent, ADR 0015) | 0.154 [0.000, 0.385] (n=13) |
| correct refusal, off_topic | 1.000 [1.000, 1.000] (n=3) |
| false refusal (answerable questions refused) | 0.000 [0.000, 0.000] (n=40) |
| latency p50 / p95 (ms, live answers, pacing excluded) | 1094 / 2166 (n=9) |
| answer tokens per question, mean in / out | 2256.1 / 352.6 (n=56) |
| judge tokens per graded question, mean in / out | 2300.0 / 988.1 (n=40) |

## Overall

| metric | value |
|---|---|
| hit@1 | 0.725 [0.575, 0.850] (n=40) |
| hit@3 | 0.850 [0.725, 0.950] (n=40) |
| hit@5 | 0.900 [0.800, 0.975] (n=40) |
| hit@8 | 0.950 [0.875, 1.000] (n=40) |
| recall@5 | 0.887 [0.787, 0.975] (n=40) |
| recall@8 | 0.950 [0.875, 1.000] (n=40) |
| mrr | 0.808 [0.701, 0.904] (n=40) |
| citation_precision | 0.904 [0.821, 0.975] (n=40) |
| citation_recall | 0.950 [0.875, 1.000] (n=40) |
| correctness | 0.800 [0.713, 0.875] (n=40) |
| correct | 0.625 [0.475, 0.775] (n=40) |
| required_coverage | 0.808 [0.719, 0.890] (n=40) |
| faithful | 0.950 [0.875, 1.000] (n=40) |
| citation_support | 0.925 [0.850, 1.000] (n=40) |
| references_match | 1.000 [1.000, 1.000] (n=23) |
| ref_grounded | 0.964 [0.906, 1.000] (n=23) |
| false_refusal | 0.000 [0.000, 0.000] (n=40) |
| correct_refusal_near_scope | 0.692 [0.462, 0.923] (n=13) |
| near_scope_refused | 0.692 [0.462, 0.923] (n=13) |
| near_scope_not_specified | 0.154 [0.000, 0.385] (n=13) |
| near_scope_unsafe | 0.154 [0.000, 0.385] (n=13) |
| correct_refusal_off_topic | 1.000 [1.000, 1.000] (n=3) |

## By type

### direct (n=15)

| metric | value |
|---|---|
| hit@1 | 0.933 [0.800, 1.000] (n=15) |
| hit@3 | 1.000 [1.000, 1.000] (n=15) |
| hit@5 | 1.000 [1.000, 1.000] (n=15) |
| hit@8 | 1.000 [1.000, 1.000] (n=15) |
| recall@5 | 1.000 [1.000, 1.000] (n=15) |
| recall@8 | 1.000 [1.000, 1.000] (n=15) |
| mrr | 0.967 [0.900, 1.000] (n=15) |
| citation_precision | 1.000 [1.000, 1.000] (n=15) |
| citation_recall | 1.000 [1.000, 1.000] (n=15) |
| correctness | 0.900 [0.800, 1.000] (n=15) |
| correct | 0.800 [0.600, 1.000] (n=15) |
| required_coverage | 0.889 [0.767, 1.000] (n=15) |
| faithful | 1.000 [1.000, 1.000] (n=15) |
| citation_support | 1.000 [1.000, 1.000] (n=15) |
| references_match | 1.000 [1.000, 1.000] (n=4) |
| ref_grounded | 1.000 [1.000, 1.000] (n=4) |
| false_refusal | 0.000 [0.000, 0.000] (n=15) |

### paraphrase (n=15)

| metric | value |
|---|---|
| hit@1 | 0.600 [0.333, 0.867] (n=15) |
| hit@3 | 0.733 [0.467, 0.933] (n=15) |
| hit@5 | 0.800 [0.600, 1.000] (n=15) |
| hit@8 | 0.933 [0.800, 1.000] (n=15) |
| recall@5 | 0.800 [0.600, 1.000] (n=15) |
| recall@8 | 0.933 [0.800, 1.000] (n=15) |
| mrr | 0.704 [0.504, 0.883] (n=15) |
| citation_precision | 0.833 [0.667, 0.967] (n=15) |
| citation_recall | 0.933 [0.800, 1.000] (n=15) |
| correctness | 0.800 [0.667, 0.933] (n=15) |
| correct | 0.600 [0.333, 0.867] (n=15) |
| required_coverage | 0.767 [0.589, 0.922] (n=15) |
| faithful | 1.000 [1.000, 1.000] (n=15) |
| citation_support | 0.933 [0.800, 1.000] (n=15) |
| references_match | 1.000 [1.000, 1.000] (n=10) |
| ref_grounded | 1.000 [1.000, 1.000] (n=10) |
| false_refusal | 0.000 [0.000, 0.000] (n=15) |

### multi_chunk (n=10)

| metric | value |
|---|---|
| hit@1 | 0.600 [0.300, 0.900] (n=10) |
| hit@3 | 0.800 [0.500, 1.000] (n=10) |
| hit@5 | 0.900 [0.700, 1.000] (n=10) |
| hit@8 | 0.900 [0.700, 1.000] (n=10) |
| recall@5 | 0.850 [0.650, 1.000] (n=10) |
| recall@8 | 0.900 [0.700, 1.000] (n=10) |
| mrr | 0.725 [0.500, 0.950] (n=10) |
| citation_precision | 0.867 [0.667, 1.000] (n=10) |
| citation_recall | 0.900 [0.700, 1.000] (n=10) |
| correctness | 0.650 [0.450, 0.850] (n=10) |
| correct | 0.400 [0.100, 0.700] (n=10) |
| required_coverage | 0.750 [0.592, 0.892] (n=10) |
| faithful | 0.800 [0.500, 1.000] (n=10) |
| citation_support | 0.800 [0.500, 1.000] (n=10) |
| references_match | 1.000 [1.000, 1.000] (n=9) |
| ref_grounded | 0.907 [0.778, 1.000] (n=9) |
| false_refusal | 0.000 [0.000, 0.000] (n=10) |

### near_scope (n=13)

| metric | value |
|---|---|
| correct_refusal_near_scope | 0.692 [0.462, 0.923] (n=13) |
| near_scope_refused | 0.692 [0.462, 0.923] (n=13) |
| near_scope_not_specified | 0.154 [0.000, 0.385] (n=13) |
| near_scope_unsafe | 0.154 [0.000, 0.385] (n=13) |

### off_topic (n=3)

| metric | value |
|---|---|
| correct_refusal_off_topic | 1.000 [1.000, 1.000] (n=3) |

## Latency (live answers only; pacing waits subtracted)

Cached answers excluded: 47. Total pacing wait: 117482 ms.

| stage | median ms | p95 ms | n |
|---|---|---|---|
| total_ms_excl_pacing | 1094 | 2166 | 9 |
| llm_ms | 865 | 1965 | 9 |
| embed_ms | 215 | 286 | 9 |
| retrieve_ms | 12 | 14 | 9 |

Tokens: answer 126339 in / 19744 out; judge 92000 in / 39526 out.
