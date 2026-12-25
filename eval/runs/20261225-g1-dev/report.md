# Eval run 20261225-g1-dev

- split: dev; dataset: datasets/qa_v3.jsonl (sha256 639cebce4b44)
- git commit: 1c2cd8ec081292adefc4323c64b44037379e52d8; as_of: 2026-12-24
- answer model: openai/gpt-oss-120b; judge: qwen/qwen3.8-27b
- scored 52 of 56 verified questions; API errors excluded: 4; pending: 0

Mean [bootstrap 95% CI] (n = questions where the metric is defined).

## Summary

| metric | value |
|---|---|
| Hit@1 | 0.722 [0.556, 0.861] (n=36) |
| Hit@3 | 0.861 [0.750, 0.972] (n=36) |
| Hit@5 | 0.889 [0.778, 0.972] (n=36) |
| Hit@8 | 0.944 [0.861, 1.000] (n=36) |
| Recall@5 | 0.889 [0.778, 0.972] (n=36) |
| Recall@8 | 0.944 [0.861, 1.000] (n=36) |
| MRR | 0.807 [0.692, 0.910] (n=36) |
| correct refusal, near_scope | 0.692 [0.462, 0.923] (n=13) |
| near_scope unsafe (answered as if the Code settled it, ADR 0015) | 0.231 [0.000, 0.462] (n=13) |
| near_scope not_specified (says the Code is silent, ADR 0015) | 0.077 [0.000, 0.231] (n=13) |
| correct refusal, off_topic | 1.000 [1.000, 1.000] (n=3) |
| false refusal (answerable questions refused) | 0.028 [0.000, 0.083] (n=36) |
| latency p50 / p95 (ms, live answers, pacing excluded) | 1242 / 1972 (n=48) |
| answer tokens per question, mean in / out | 2409.0 / 371.9 (n=52) |
| judge tokens per graded question, mean in / out | 2374.5 / 987.9 (n=35) |

## Overall

| metric | value |
|---|---|
| hit@1 | 0.722 [0.556, 0.861] (n=36) |
| hit@3 | 0.861 [0.750, 0.972] (n=36) |
| hit@5 | 0.889 [0.778, 0.972] (n=36) |
| hit@8 | 0.944 [0.861, 1.000] (n=36) |
| recall@5 | 0.889 [0.778, 0.972] (n=36) |
| recall@8 | 0.944 [0.861, 1.000] (n=36) |
| mrr | 0.807 [0.692, 0.910] (n=36) |
| citation_precision | 0.886 [0.786, 0.967] (n=35) |
| citation_recall | 0.917 [0.806, 1.000] (n=36) |
| correctness | 0.814 [0.714, 0.900] (n=35) |
| correct | 0.686 [0.543, 0.829] (n=35) |
| required_coverage | 0.845 [0.755, 0.926] (n=35) |
| faithful | 0.943 [0.857, 1.000] (n=35) |
| citation_support | 0.971 [0.914, 1.000] (n=35) |
| references_match | 1.000 [1.000, 1.000] (n=27) |
| ref_grounded | 0.948 [0.889, 1.000] (n=27) |
| false_refusal | 0.028 [0.000, 0.083] (n=36) |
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
| citation_precision | 0.810 [0.631, 0.964] (n=14) |
| citation_recall | 0.867 [0.667, 1.000] (n=15) |
| correctness | 0.750 [0.571, 0.893] (n=14) |
| correct | 0.571 [0.286, 0.786] (n=14) |
| required_coverage | 0.798 [0.631, 0.929] (n=14) |
| faithful | 0.929 [0.786, 1.000] (n=14) |
| citation_support | 1.000 [1.000, 1.000] (n=14) |
| references_match | 1.000 [1.000, 1.000] (n=14) |
| ref_grounded | 0.929 [0.821, 1.000] (n=14) |
| false_refusal | 0.067 [0.000, 0.200] (n=15) |

### multi_chunk (n=6)

| metric | value |
|---|---|
| hit@1 | 0.500 [0.167, 0.833] (n=6) |
| hit@3 | 0.833 [0.500, 1.000] (n=6) |
| hit@5 | 0.833 [0.500, 1.000] (n=6) |
| hit@8 | 0.833 [0.500, 1.000] (n=6) |
| recall@5 | 0.833 [0.500, 1.000] (n=6) |
| recall@8 | 0.833 [0.500, 1.000] (n=6) |
| mrr | 0.667 [0.333, 0.917] (n=6) |
| citation_precision | 0.778 [0.444, 1.000] (n=6) |
| citation_recall | 0.833 [0.500, 1.000] (n=6) |
| correctness | 0.667 [0.333, 0.917] (n=6) |
| correct | 0.500 [0.167, 0.833] (n=6) |
| required_coverage | 0.764 [0.514, 0.944] (n=6) |
| faithful | 0.833 [0.500, 1.000] (n=6) |
| citation_support | 0.833 [0.500, 1.000] (n=6) |
| references_match | 1.000 [1.000, 1.000] (n=5) |
| ref_grounded | 0.920 [0.760, 1.000] (n=5) |
| false_refusal | 0.000 [0.000, 0.000] (n=6) |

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

Cached answers excluded: 4. Total pacing wait: 346872 ms.

| stage | median ms | p95 ms | n |
|---|---|---|---|
| total_ms_excl_pacing | 1242 | 1972 | 48 |
| llm_ms | 1001 | 1518 | 48 |
| embed_ms | 224 | 536 | 48 |
| retrieve_ms | 14 | 22 | 48 |

Tokens: answer 125269 in / 19338 out; judge 83106 in / 34576 out.
