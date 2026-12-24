# Eval run 20261225-dev-baseline

- split: dev; dataset: datasets/qa_v1.jsonl (sha256 69b063321e4a)
- git commit: 80f5662a3f32d924138ce95505080aa5c207b400; as_of: 2026-12-24
- answer model: openai/gpt-oss-120b; judge: qwen/qwen3.8-27b
- scored 47 of 47 verified questions; API errors excluded: 0; pending: 0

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
| correct refusal, near_scope | 0.250 [0.000, 0.750] (n=4) |
| correct refusal, off_topic | 1.000 [1.000, 1.000] (n=3) |
| false refusal (answerable questions refused) | 0.000 [0.000, 0.000] (n=40) |
| latency p50 / p95 (ms, live answers, pacing excluded) | 1178 / 1765 (n=31) |
| answer tokens per question, mean in / out | 2245.2 / 355.7 (n=47) |
| judge tokens per graded question, mean in / out | 942.4 / 777.8 (n=40) |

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
| correctness | 0.812 [0.725, 0.887] (n=40) |
| correct | 0.650 [0.500, 0.800] (n=40) |
| required_coverage | - |
| faithful | 0.900 [0.800, 0.975] (n=40) |
| references_match | 0.957 [0.870, 1.000] (n=23) |
| ref_grounded | 0.964 [0.906, 1.000] (n=23) |
| false_refusal | 0.000 [0.000, 0.000] (n=40) |
| correct_refusal_near_scope | 0.250 [0.000, 0.750] (n=4) |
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
| correctness | 0.833 [0.700, 0.933] (n=15) |
| correct | 0.667 [0.400, 0.867] (n=15) |
| faithful | 1.000 [1.000, 1.000] (n=15) |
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
| correctness | 0.833 [0.700, 0.933] (n=15) |
| correct | 0.667 [0.400, 0.867] (n=15) |
| faithful | 0.867 [0.667, 1.000] (n=15) |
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
| correctness | 0.750 [0.500, 0.950] (n=10) |
| correct | 0.600 [0.300, 0.900] (n=10) |
| faithful | 0.800 [0.500, 1.000] (n=10) |
| references_match | 0.889 [0.667, 1.000] (n=9) |
| ref_grounded | 0.907 [0.778, 1.000] (n=9) |
| false_refusal | 0.000 [0.000, 0.000] (n=10) |

### near_scope (n=4)

| metric | value |
|---|---|
| correct_refusal_near_scope | 0.250 [0.000, 0.750] (n=4) |

### off_topic (n=3)

| metric | value |
|---|---|
| correct_refusal_off_topic | 1.000 [1.000, 1.000] (n=3) |

## Latency (live answers only; pacing waits subtracted)

Cached answers excluded: 16. Total pacing wait: 210349 ms.

| stage | median ms | p95 ms | n |
|---|---|---|---|
| total_ms_excl_pacing | 1178 | 1765 | 31 |
| llm_ms | 882 | 1488 | 31 |
| embed_ms | 233 | 586 | 31 |
| retrieve_ms | 14 | 21 | 31 |

Tokens: answer 105525 in / 16716 out; judge 37696 in / 31111 out.
