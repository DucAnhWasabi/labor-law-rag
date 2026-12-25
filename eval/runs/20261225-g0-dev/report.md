# Eval run 20261225-g0-dev

- split: dev; dataset: datasets/qa_v2.jsonl (sha256 fcd564a1758a)
- git commit: 9d8709e74a9f8cfad1da8278eee6277472724561; as_of: 2026-12-24
- answer model: openai/gpt-oss-120b; judge: qwen/qwen3.8-27b
- scored 46 of 47 verified questions; API errors excluded: 1; pending: 0

Mean [bootstrap 95% CI] (n = questions where the metric is defined).

## Summary

| metric | value |
|---|---|
| Hit@1 | 0.744 [0.615, 0.872] (n=39) |
| Hit@3 | 0.872 [0.769, 0.974] (n=39) |
| Hit@5 | 0.897 [0.795, 0.974] (n=39) |
| Hit@8 | 0.949 [0.872, 1.000] (n=39) |
| Recall@5 | 0.885 [0.782, 0.974] (n=39) |
| Recall@8 | 0.949 [0.872, 1.000] (n=39) |
| MRR | 0.822 [0.716, 0.915] (n=39) |
| correct refusal, near_scope | 0.250 [0.000, 0.750] (n=4) |
| correct refusal, off_topic | 1.000 [1.000, 1.000] (n=3) |
| false refusal (answerable questions refused) | 0.000 [0.000, 0.000] (n=39) |
| latency p50 / p95 (ms, live answers, pacing excluded) | - / - (n=0) |
| answer tokens per question, mean in / out | 2228.8 / 346.7 (n=46) |
| judge tokens per graded question, mean in / out | 2270.3 / 983.5 (n=39) |

## Overall

| metric | value |
|---|---|
| hit@1 | 0.744 [0.615, 0.872] (n=39) |
| hit@3 | 0.872 [0.769, 0.974] (n=39) |
| hit@5 | 0.897 [0.795, 0.974] (n=39) |
| hit@8 | 0.949 [0.872, 1.000] (n=39) |
| recall@5 | 0.885 [0.782, 0.974] (n=39) |
| recall@8 | 0.949 [0.872, 1.000] (n=39) |
| mrr | 0.822 [0.716, 0.915] (n=39) |
| citation_precision | 0.915 [0.829, 0.979] (n=39) |
| citation_recall | 0.949 [0.872, 1.000] (n=39) |
| correctness | 0.795 [0.705, 0.885] (n=39) |
| correct | 0.615 [0.462, 0.769] (n=39) |
| required_coverage | 0.803 [0.709, 0.887] (n=39) |
| faithful | 0.949 [0.872, 1.000] (n=39) |
| citation_support | 0.949 [0.872, 1.000] (n=39) |
| references_match | 1.000 [1.000, 1.000] (n=22) |
| ref_grounded | 0.962 [0.902, 1.000] (n=22) |
| false_refusal | 0.000 [0.000, 0.000] (n=39) |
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
| correctness | 0.900 [0.800, 1.000] (n=15) |
| correct | 0.800 [0.600, 1.000] (n=15) |
| required_coverage | 0.889 [0.767, 1.000] (n=15) |
| faithful | 1.000 [1.000, 1.000] (n=15) |
| citation_support | 1.000 [1.000, 1.000] (n=15) |
| references_match | 1.000 [1.000, 1.000] (n=4) |
| ref_grounded | 1.000 [1.000, 1.000] (n=4) |
| false_refusal | 0.000 [0.000, 0.000] (n=15) |

### paraphrase (n=14)

| metric | value |
|---|---|
| hit@1 | 0.643 [0.357, 0.857] (n=14) |
| hit@3 | 0.786 [0.571, 1.000] (n=14) |
| hit@5 | 0.786 [0.571, 1.000] (n=14) |
| hit@8 | 0.929 [0.786, 1.000] (n=14) |
| recall@5 | 0.786 [0.571, 1.000] (n=14) |
| recall@8 | 0.929 [0.786, 1.000] (n=14) |
| mrr | 0.736 [0.532, 0.929] (n=14) |
| citation_precision | 0.857 [0.679, 1.000] (n=14) |
| citation_recall | 0.929 [0.786, 1.000] (n=14) |
| correctness | 0.786 [0.643, 0.893] (n=14) |
| correct | 0.571 [0.286, 0.786] (n=14) |
| required_coverage | 0.750 [0.571, 0.905] (n=14) |
| faithful | 1.000 [1.000, 1.000] (n=14) |
| citation_support | 1.000 [1.000, 1.000] (n=14) |
| references_match | 1.000 [1.000, 1.000] (n=9) |
| ref_grounded | 1.000 [1.000, 1.000] (n=9) |
| false_refusal | 0.000 [0.000, 0.000] (n=14) |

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

### near_scope (n=4)

| metric | value |
|---|---|
| correct_refusal_near_scope | 0.250 [0.000, 0.750] (n=4) |

### off_topic (n=3)

| metric | value |
|---|---|
| correct_refusal_off_topic | 1.000 [1.000, 1.000] (n=3) |

## Latency (live answers only; pacing waits subtracted)

Cached answers excluded: 46. Total pacing wait: 0 ms.

| stage | median ms | p95 ms | n |
|---|---|---|---|
| total_ms_excl_pacing | - | - | 0 |
| llm_ms | - | - | 0 |
| embed_ms | - | - | 0 |
| retrieve_ms | - | - | 0 |

Tokens: answer 102523 in / 15949 out; judge 88541 in / 38355 out.
