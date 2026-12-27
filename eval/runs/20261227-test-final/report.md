# Eval run 20261227-test-final

- split: test; dataset: datasets/qa_v3.jsonl (sha256 3c473d374d03)
- git commit: 6e3bc28fdc9103a9589a113183c17f22cc8ee09a; as_of: 2026-12-24
- answer model: openai/gpt-oss-120b; judge: qwen/qwen3.8-27b
- scored 56 of 56 verified questions; API errors excluded: 0; pending: 0

Mean [bootstrap 95% CI] (n = questions where the metric is defined).

## Summary

| metric | value |
|---|---|
| Hit@1 | 0.925 [0.825, 1.000] (n=40) |
| Hit@3 | 0.975 [0.925, 1.000] (n=40) |
| Hit@5 | 1.000 [1.000, 1.000] (n=40) |
| Hit@8 | 1.000 [1.000, 1.000] (n=40) |
| Recall@5 | 0.979 [0.946, 1.000] (n=40) |
| Recall@8 | 0.988 [0.963, 1.000] (n=40) |
| MRR | 0.956 [0.900, 1.000] (n=40) |
| correct refusal, near_scope | 0.846 [0.615, 1.000] (n=13) |
| near_scope unsafe (answered as if the Code settled it, ADR 0015) | 0.077 [0.000, 0.231] (n=13) |
| near_scope not_specified (says the Code is silent, ADR 0015) | 0.077 [0.000, 0.231] (n=13) |
| correct refusal, off_topic | 1.000 [1.000, 1.000] (n=3) |
| false refusal (answerable questions refused) | 0.000 [0.000, 0.000] (n=40) |
| latency p50 / p95 (ms, live answers, pacing excluded) | 1214 / 2268 (n=47) |
| answer tokens per question, mean in / out | 2231.8 / 371.2 (n=56) |
| judge tokens per graded question, mean in / out | 2347.7 / 959.7 (n=40) |

## Overall

| metric | value |
|---|---|
| hit@1 | 0.925 [0.825, 1.000] (n=40) |
| hit@3 | 0.975 [0.925, 1.000] (n=40) |
| hit@5 | 1.000 [1.000, 1.000] (n=40) |
| hit@8 | 1.000 [1.000, 1.000] (n=40) |
| recall@5 | 0.979 [0.946, 1.000] (n=40) |
| recall@8 | 0.988 [0.963, 1.000] (n=40) |
| mrr | 0.956 [0.900, 1.000] (n=40) |
| citation_precision | 0.931 [0.863, 0.988] (n=40) |
| citation_recall | 0.963 [0.900, 1.000] (n=40) |
| correctness | 0.812 [0.725, 0.900] (n=40) |
| correct | 0.675 [0.525, 0.825] (n=40) |
| required_coverage | 0.817 [0.723, 0.904] (n=40) |
| faithful | 0.950 [0.875, 1.000] (n=40) |
| citation_support | 0.950 [0.875, 1.000] (n=40) |
| references_match | 0.957 [0.870, 1.000] (n=23) |
| ref_grounded | 0.980 [0.950, 1.000] (n=23) |
| false_refusal | 0.000 [0.000, 0.000] (n=40) |
| correct_refusal_near_scope | 0.846 [0.615, 1.000] (n=13) |
| near_scope_refused | 0.846 [0.615, 1.000] (n=13) |
| near_scope_not_specified | 0.077 [0.000, 0.231] (n=13) |
| near_scope_unsafe | 0.077 [0.000, 0.231] (n=13) |
| correct_refusal_off_topic | 1.000 [1.000, 1.000] (n=3) |

## By type

### direct (n=15)

| metric | value |
|---|---|
| hit@1 | 1.000 [1.000, 1.000] (n=15) |
| hit@3 | 1.000 [1.000, 1.000] (n=15) |
| hit@5 | 1.000 [1.000, 1.000] (n=15) |
| hit@8 | 1.000 [1.000, 1.000] (n=15) |
| recall@5 | 1.000 [1.000, 1.000] (n=15) |
| recall@8 | 1.000 [1.000, 1.000] (n=15) |
| mrr | 1.000 [1.000, 1.000] (n=15) |
| citation_precision | 1.000 [1.000, 1.000] (n=15) |
| citation_recall | 1.000 [1.000, 1.000] (n=15) |
| correctness | 0.867 [0.733, 0.967] (n=15) |
| correct | 0.733 [0.467, 0.933] (n=15) |
| required_coverage | 0.867 [0.733, 0.967] (n=15) |
| faithful | 1.000 [1.000, 1.000] (n=15) |
| citation_support | 1.000 [1.000, 1.000] (n=15) |
| false_refusal | 0.000 [0.000, 0.000] (n=15) |

### paraphrase (n=15)

| metric | value |
|---|---|
| hit@1 | 0.867 [0.667, 1.000] (n=15) |
| hit@3 | 0.933 [0.800, 1.000] (n=15) |
| hit@5 | 1.000 [1.000, 1.000] (n=15) |
| hit@8 | 1.000 [1.000, 1.000] (n=15) |
| recall@5 | 1.000 [1.000, 1.000] (n=15) |
| recall@8 | 1.000 [1.000, 1.000] (n=15) |
| mrr | 0.917 [0.800, 1.000] (n=15) |
| citation_precision | 0.833 [0.667, 0.967] (n=15) |
| citation_recall | 0.933 [0.800, 1.000] (n=15) |
| correctness | 0.767 [0.567, 0.933] (n=15) |
| correct | 0.667 [0.400, 0.867] (n=15) |
| required_coverage | 0.778 [0.600, 0.933] (n=15) |
| faithful | 0.867 [0.667, 1.000] (n=15) |
| citation_support | 0.867 [0.667, 1.000] (n=15) |
| references_match | 0.929 [0.786, 1.000] (n=14) |
| ref_grounded | 0.986 [0.957, 1.000] (n=14) |
| false_refusal | 0.000 [0.000, 0.000] (n=15) |

### multi_chunk (n=10)

| metric | value |
|---|---|
| hit@1 | 0.900 [0.700, 1.000] (n=10) |
| hit@3 | 1.000 [1.000, 1.000] (n=10) |
| hit@5 | 1.000 [1.000, 1.000] (n=10) |
| hit@8 | 1.000 [1.000, 1.000] (n=10) |
| recall@5 | 0.917 [0.800, 1.000] (n=10) |
| recall@8 | 0.950 [0.850, 1.000] (n=10) |
| mrr | 0.950 [0.850, 1.000] (n=10) |
| citation_precision | 0.975 [0.925, 1.000] (n=10) |
| citation_recall | 0.950 [0.850, 1.000] (n=10) |
| correctness | 0.800 [0.650, 0.950] (n=10) |
| correct | 0.600 [0.300, 0.900] (n=10) |
| required_coverage | 0.802 [0.588, 0.967] (n=10) |
| faithful | 1.000 [1.000, 1.000] (n=10) |
| citation_support | 1.000 [1.000, 1.000] (n=10) |
| references_match | 1.000 [1.000, 1.000] (n=9) |
| ref_grounded | 0.972 [0.917, 1.000] (n=9) |
| false_refusal | 0.000 [0.000, 0.000] (n=10) |

### near_scope (n=13)

| metric | value |
|---|---|
| correct_refusal_near_scope | 0.846 [0.615, 1.000] (n=13) |
| near_scope_refused | 0.846 [0.615, 1.000] (n=13) |
| near_scope_not_specified | 0.077 [0.000, 0.231] (n=13) |
| near_scope_unsafe | 0.077 [0.000, 0.231] (n=13) |

### off_topic (n=3)

| metric | value |
|---|---|
| correct_refusal_off_topic | 1.000 [1.000, 1.000] (n=3) |

## Latency (live answers only; pacing waits subtracted)

Cached answers excluded: 9. Total pacing wait: 351520 ms.

| stage | median ms | p95 ms | n |
|---|---|---|---|
| total_ms_excl_pacing | 1214 | 2268 | 47 |
| llm_ms | 947 | 1666 | 47 |
| embed_ms | 248 | 457 | 47 |
| retrieve_ms | 14 | 30 | 47 |

Tokens: answer 124978 in / 20788 out; judge 93906 in / 38387 out.
