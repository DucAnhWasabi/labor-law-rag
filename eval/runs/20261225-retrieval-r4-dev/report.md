# Retrieval experiment R4 20261225-retrieval-r4-dev

- produced by `python -m app.evaluation.retrieval_r4 --split dev` (dataset datasets/qa_v2.jsonl, sha256 fcd564a1758a)
- git commit: eb82d5271501b7907d4edba4d06877375695b983; dirty: False
- 40 answerable verified dev questions; top 8 kept per config; no LLM call
- embedding bge-m3:BAAI/bge-m3@5617a9f61b028005a4858fdac845db406aefb181; reranker bge-reranker-v2-m3:BAAI/bge-reranker-v2-m3@953dc6f6f85a1b2dbfca4c34a2796e7dde08d41e; torch threads 4

Mean [bootstrap 95% CI]. Latency = embedding + dense search + the config's reranking.

## Configs

| config | hit@1 | hit@3 | hit@5 | hit@8 | recall@5 | recall@8 | mrr | latency p50 / p95 ms |
|---|---|---|---|---|---|---|---|---|
| R0 | 0.725 [0.575, 0.850] | 0.850 [0.725, 0.950] | 0.900 [0.800, 0.975] | 0.950 [0.875, 1.000] | 0.887 [0.787, 0.975] | 0.950 [0.875, 1.000] | 0.808 [0.701, 0.904] | 6233 / 15290 |
| R4-10 | 0.850 [0.725, 0.950] | 0.925 [0.825, 1.000] | 0.950 [0.875, 1.000] | 0.950 [0.875, 1.000] | 0.950 [0.875, 1.000] | 0.950 [0.875, 1.000] | 0.890 [0.798, 0.963] | 13277 / 28943 |
| R4-15 | 0.850 [0.725, 0.950] | 0.900 [0.800, 0.975] | 0.950 [0.875, 1.000] | 0.950 [0.875, 1.000] | 0.950 [0.875, 1.000] | 0.950 [0.875, 1.000] | 0.883 [0.787, 0.963] | 17341 / 29912 |
| R4-20 | 0.875 [0.775, 0.975] | 0.925 [0.825, 1.000] | 0.975 [0.925, 1.000] | 0.975 [0.925, 1.000] | 0.956 [0.887, 1.000] | 0.956 [0.887, 1.000] | 0.908 [0.825, 0.981] | 22321 / 37061 |
| R4-10-int8 | 0.825 [0.700, 0.925] | 0.900 [0.800, 0.975] | 0.950 [0.875, 1.000] | 0.950 [0.875, 1.000] | 0.938 [0.863, 1.000] | 0.950 [0.875, 1.000] | 0.874 [0.779, 0.950] | 9478 / 22709 |
| R4-15-int8 | 0.825 [0.700, 0.925] | 0.900 [0.800, 0.975] | 0.925 [0.825, 1.000] | 0.950 [0.875, 1.000] | 0.912 [0.825, 0.988] | 0.950 [0.875, 1.000] | 0.868 [0.769, 0.950] | 11654 / 24342 |
| R4-20-int8 | 0.850 [0.725, 0.950] | 0.900 [0.800, 0.975] | 0.925 [0.825, 1.000] | 0.950 [0.875, 1.000] | 0.894 [0.794, 0.975] | 0.931 [0.850, 1.000] | 0.885 [0.792, 0.963] | 14880 / 26906 |

- R0: dense bge-m3 (baseline)
- R4-10: dense top 10 reranked by bge-reranker-v2-m3 (full precision)
- R4-15: dense top 15 reranked by bge-reranker-v2-m3 (full precision)
- R4-20: dense top 20 reranked by bge-reranker-v2-m3 (full precision)
- R4-10-int8: dense top 10 reranked by bge-reranker-v2-m3 (dynamic int8)
- R4-15-int8: dense top 15 reranked by bge-reranker-v2-m3 (dynamic int8)
- R4-20-int8: dense top 20 reranked by bge-reranker-v2-m3 (dynamic int8)

## Choice (rule fixed before the run)

Qualifies: p95 <= 3000 ms and MRR - R0 with a paired 95% CI above 0; then highest MRR, then lower p95; none qualifies -> R0.

| config | p95 <= 3 s | MRR CI above 0 |
|---|---|---|
| R4-10 | no | yes |
| R4-15 | no | yes |
| R4-20 | no | yes |
| R4-10-int8 | no | yes |
| R4-15-int8 | no | no |
| R4-20-int8 | no | yes |

**Choice: R0** (no R4 config qualifies; R0 is kept).

## Against R0 (same questions): mean difference [paired bootstrap 95% CI]

| pair | hit@1 | hit@3 | hit@5 | hit@8 | recall@5 | recall@8 | mrr |
|---|---|---|---|---|---|---|---|
| R4-10 - R0 | +0.125 [+0.000, +0.250] | +0.075 [+0.000, +0.175] | +0.050 [+0.000, +0.125] | +0.000 [+0.000, +0.000] | +0.062 [+0.000, +0.138] | +0.000 [+0.000, +0.000] | +0.082 [+0.015, +0.152] |
| R4-15 - R0 | +0.125 [+0.000, +0.250] | +0.050 [+0.000, +0.125] | +0.050 [+0.000, +0.125] | +0.000 [+0.000, +0.000] | +0.062 [+0.000, +0.138] | +0.000 [+0.000, +0.000] | +0.076 [+0.011, +0.144] |
| R4-20 - R0 | +0.150 [+0.025, +0.275] | +0.075 [+0.000, +0.175] | +0.075 [+0.000, +0.175] | +0.025 [+0.000, +0.075] | +0.069 [+0.006, +0.150] | +0.006 [+0.000, +0.019] | +0.101 [+0.024, +0.185] |
| R4-10-int8 - R0 | +0.100 [-0.025, +0.225] | +0.050 [+0.000, +0.125] | +0.050 [+0.000, +0.125] | +0.000 [+0.000, +0.000] | +0.050 [+0.000, +0.125] | +0.000 [+0.000, +0.000] | +0.066 [+0.002, +0.134] |
| R4-15-int8 - R0 | +0.100 [-0.025, +0.225] | +0.050 [+0.000, +0.125] | +0.025 [+0.000, +0.075] | +0.000 [+0.000, +0.000] | +0.025 [+0.000, +0.075] | +0.000 [+0.000, +0.000] | +0.060 [-0.002, +0.127] |
| R4-20-int8 - R0 | +0.125 [+0.000, +0.250] | +0.050 [+0.000, +0.125] | +0.025 [+0.000, +0.075] | +0.000 [-0.075, +0.075] | +0.006 [+0.000, +0.019] | -0.019 [-0.075, +0.019] | +0.078 [+0.004, +0.163] |

## Recall@5 of R4 against Recall@8 of R0 (5 clauses to the model instead of 8)

| config | Recall@5 | R0 Recall@8 | difference [paired 95% CI] |
|---|---|---|---|
| R4-10 | 0.950 [0.875, 1.000] | 0.950 [0.875, 1.000] | +0.000 [+0.000, +0.000] |
| R4-15 | 0.950 [0.875, 1.000] | 0.950 [0.875, 1.000] | +0.000 [+0.000, +0.000] |
| R4-20 | 0.956 [0.887, 1.000] | 0.950 [0.875, 1.000] | +0.006 [+0.000, +0.019] |
| R4-10-int8 | 0.938 [0.863, 1.000] | 0.950 [0.875, 1.000] | -0.013 [-0.037, +0.000] |
| R4-15-int8 | 0.912 [0.825, 0.988] | 0.950 [0.875, 1.000] | -0.037 [-0.100, +0.000] |
| R4-20-int8 | 0.894 [0.794, 0.975] | 0.950 [0.875, 1.000] | -0.056 [-0.138, +0.006] |

## Questions that change against R0

- R4-10, hit@8: miss → hit: none; hit → miss: none
- R4-10, hit@1: miss → hit: dir-05, par-01, par-16, par-23, mul-05, mul-13; hit → miss: par-03
- R4-15, hit@8: miss → hit: none; hit → miss: none
- R4-15, hit@1: miss → hit: dir-05, par-01, par-16, par-23, mul-05, mul-13; hit → miss: par-03
- R4-20, hit@8: miss → hit: mul-02; hit → miss: none
- R4-20, hit@1: miss → hit: dir-05, par-01, par-16, par-23, mul-02, mul-05, mul-13; hit → miss: par-03
- R4-10-int8, hit@8: miss → hit: none; hit → miss: none
- R4-10-int8, hit@1: miss → hit: dir-05, par-01, par-16, mul-05, mul-13; hit → miss: par-03
- R4-15-int8, hit@8: miss → hit: none; hit → miss: none
- R4-15-int8, hit@1: miss → hit: dir-05, par-01, par-16, mul-05, mul-13; hit → miss: par-03
- R4-20-int8, hit@8: miss → hit: mul-02; hit → miss: par-26
- R4-20-int8, hit@1: miss → hit: dir-05, par-01, par-16, mul-02, mul-05, mul-13; hit → miss: par-03

## Latency per stage (ms, per question)

| stage | p50 | p95 |
|---|---|---|
| embed_ms | 6429.4 | 15271.6 |
| dense_ms | 22.0 | 65.6 |
| rerank_R4-10_ms | 6942.2 | 15595.2 |
| rerank_R4-15_ms | 10385.4 | 20872.0 |
| rerank_R4-20_ms | 13879.0 | 25699.7 |
| rerank_R4-10-int8_ms | 3437.1 | 8679.2 |
| rerank_R4-15-int8_ms | 5601.3 | 11964.0 |
| rerank_R4-20-int8_ms | 7559.9 | 14610.5 |

## Memory (resident set of the process, MB)

| after loading | RSS |
|---|---|
| start | 265 |
| law chunks | 282 |
| embedding model | 744 |
| reranker full precision | 1058 |
| reranker int8 | 3822 |
| peak (VmHWM) | 5464 |

Load time (s): embedding model 5.9, reranker full precision 7.5, reranker int8 24.3.

R0 check: R0 top 8 equals the ranking recorded by run 20261225-dev-baseline for 47 questions, differs for 0.

Machine: x86_64, 8 logical CPUs visible to the container
