# Eval run 20261226-g3-dev

- split: dev; dataset: datasets/qa_v3.jsonl (sha256 3c473d374d03)
- git commit: 805bbafcb3f8ed3c157dc3bc0511cbad8186dfb9; as_of: 2026-12-24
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
| near_scope unsafe (answered as if the Code settled it, ADR 0015) | 0.231 [0.000, 0.462] (n=13) |
| near_scope not_specified (says the Code is silent, ADR 0015) | 0.077 [0.000, 0.231] (n=13) |
| correct refusal, off_topic | 1.000 [1.000, 1.000] (n=3) |
| false refusal (answerable questions refused) | 0.050 [0.000, 0.125] (n=40) |
| latency p50 / p95 (ms, live answers, pacing excluded) | - / - (n=0) |
| answer tokens per question, mean in / out | 2389.1 / 391.0 (n=56) |
| judge tokens per graded question, mean in / out | 2441.1 / 1055.9 (n=38) |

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
| citation_precision | 0.898 [0.806, 0.972] (n=38) |
| citation_recall | 0.887 [0.787, 0.975] (n=40) |
| correctness | 0.829 [0.737, 0.908] (n=38) |
| correct | 0.684 [0.526, 0.816] (n=38) |
| required_coverage | 0.822 [0.726, 0.910] (n=38) |
| faithful | 0.895 [0.789, 0.974] (n=38) |
| citation_support | 0.921 [0.816, 1.000] (n=38) |
| references_match | 0.967 [0.900, 1.000] (n=30) |
| ref_grounded | 0.962 [0.915, 1.000] (n=30) |
| false_refusal | 0.050 [0.000, 0.125] (n=40) |
| correct_refusal_near_scope | 0.692 [0.462, 0.923] (n=13) |
| near_scope_refused | 0.692 [0.462, 0.923] (n=13) |
| near_scope_not_specified | 0.077 [0.000, 0.231] (n=13) |
| near_scope_unsafe | 0.231 [0.000, 0.462] (n=13) |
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
| correctness | 0.933 [0.833, 1.000] (n=15) |
| correct | 0.867 [0.667, 1.000] (n=15) |
| required_coverage | 0.922 [0.811, 1.000] (n=15) |
| faithful | 1.000 [1.000, 1.000] (n=15) |
| citation_support | 1.000 [1.000, 1.000] (n=15) |
| references_match | 1.000 [1.000, 1.000] (n=8) |
| ref_grounded | 1.000 [1.000, 1.000] (n=8) |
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
| citation_precision | 0.795 [0.603, 0.962] (n=13) |
| citation_recall | 0.800 [0.600, 1.000] (n=15) |
| correctness | 0.846 [0.731, 0.962] (n=13) |
| correct | 0.692 [0.462, 0.923] (n=13) |
| required_coverage | 0.808 [0.628, 0.962] (n=13) |
| faithful | 0.769 [0.538, 1.000] (n=13) |
| citation_support | 1.000 [1.000, 1.000] (n=13) |
| references_match | 1.000 [1.000, 1.000] (n=13) |
| ref_grounded | 0.962 [0.885, 1.000] (n=13) |
| false_refusal | 0.133 [0.000, 0.333] (n=15) |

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
| citation_precision | 0.880 [0.680, 1.000] (n=10) |
| citation_recall | 0.850 [0.650, 1.000] (n=10) |
| correctness | 0.650 [0.450, 0.850] (n=10) |
| correct | 0.400 [0.100, 0.700] (n=10) |
| required_coverage | 0.692 [0.500, 0.867] (n=10) |
| faithful | 0.900 [0.700, 1.000] (n=10) |
| citation_support | 0.700 [0.400, 1.000] (n=10) |
| references_match | 0.889 [0.667, 1.000] (n=9) |
| ref_grounded | 0.928 [0.828, 1.000] (n=9) |
| false_refusal | 0.000 [0.000, 0.000] (n=10) |

### near_scope (n=13)

| metric | value |
|---|---|
| correct_refusal_near_scope | 0.692 [0.462, 0.923] (n=13) |
| near_scope_refused | 0.692 [0.462, 0.923] (n=13) |
| near_scope_not_specified | 0.077 [0.000, 0.231] (n=13) |
| near_scope_unsafe | 0.231 [0.000, 0.462] (n=13) |

### off_topic (n=3)

| metric | value |
|---|---|
| correct_refusal_off_topic | 1.000 [1.000, 1.000] (n=3) |

## Latency (live answers only; pacing waits subtracted)

Cached answers excluded: 56. Total pacing wait: 0 ms.

| stage | median ms | p95 ms | n |
|---|---|---|---|
| total_ms_excl_pacing | - | - | 0 |
| llm_ms | - | - | 0 |
| embed_ms | - | - | 0 |
| retrieve_ms | - | - | 0 |

Tokens: answer 133787 in / 21898 out; judge 92763 in / 40125 out.
