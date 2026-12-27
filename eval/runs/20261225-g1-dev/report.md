# Eval run 20261225-g1-dev

- split: dev; dataset: datasets/qa_v3.jsonl (sha256 3c473d374d03)
- git commit: 1c2cd8ec081292adefc4323c64b44037379e52d8; as_of: 2026-12-24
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
| false refusal (answerable questions refused) | 0.025 [0.000, 0.075] (n=40) |
| latency p50 / p95 (ms, live answers, pacing excluded) | 1242 / 1972 (n=48) |
| answer tokens per question, mean in / out | 2389.1 / 391.0 (n=56) |
| judge tokens per graded question, mean in / out | 2440.2 / 1070.3 (n=39) |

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
| citation_precision | 0.879 [0.790, 0.956] (n=39) |
| citation_recall | 0.925 [0.825, 1.000] (n=40) |
| correctness | 0.821 [0.731, 0.897] (n=39) |
| correct | 0.667 [0.513, 0.821] (n=39) |
| required_coverage | 0.840 [0.752, 0.917] (n=39) |
| faithful | 0.923 [0.821, 1.000] (n=39) |
| citation_support | 0.897 [0.795, 0.974] (n=39) |
| references_match | 0.935 [0.839, 1.000] (n=31) |
| ref_grounded | 0.931 [0.866, 0.984] (n=31) |
| false_refusal | 0.025 [0.000, 0.075] (n=40) |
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
| correctness | 0.821 [0.679, 0.929] (n=14) |
| correct | 0.643 [0.357, 0.857] (n=14) |
| required_coverage | 0.821 [0.655, 0.952] (n=14) |
| faithful | 0.929 [0.786, 1.000] (n=14) |
| citation_support | 0.929 [0.786, 1.000] (n=14) |
| references_match | 1.000 [1.000, 1.000] (n=14) |
| ref_grounded | 0.929 [0.821, 1.000] (n=14) |
| false_refusal | 0.067 [0.000, 0.200] (n=15) |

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
| citation_precision | 0.797 [0.580, 0.967] (n=10) |
| citation_recall | 0.900 [0.700, 1.000] (n=10) |
| correctness | 0.650 [0.450, 0.850] (n=10) |
| correct | 0.400 [0.100, 0.700] (n=10) |
| required_coverage | 0.742 [0.575, 0.892] (n=10) |
| faithful | 0.800 [0.500, 1.000] (n=10) |
| citation_support | 0.700 [0.400, 1.000] (n=10) |
| references_match | 0.778 [0.444, 1.000] (n=9) |
| ref_grounded | 0.872 [0.733, 1.000] (n=9) |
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

Cached answers excluded: 8. Total pacing wait: 346872 ms.

| stage | median ms | p95 ms | n |
|---|---|---|---|
| total_ms_excl_pacing | 1242 | 1972 | 48 |
| llm_ms | 1001 | 1518 | 48 |
| embed_ms | 224 | 536 | 48 |
| retrieve_ms | 14 | 22 | 48 |

Tokens: answer 133787 in / 21898 out; judge 95168 in / 41740 out.
