# Retrieval experiment R4 20261225-retrieval-r4-int8-dev

- produced by `python -m app.evaluation.retrieval_r4 --split dev --configs R4-10-int8` (dataset datasets/qa_v2.jsonl, sha256 580771ac1d50)
- git commit: 4c81b93409bd2d23cfc32e75c7651a238efc3902; dirty: False
- 40 answerable verified dev questions; top 8 kept per config; no LLM call
- embedding bge-m3:BAAI/bge-m3@5617a9f61b028005a4858fdac845db406aefb181; reranker bge-reranker-v2-m3:BAAI/bge-reranker-v2-m3@953dc6f6f85a1b2dbfca4c34a2796e7dde08d41e; torch threads 4

Mean [bootstrap 95% CI]. Latency = embedding + dense search + the config's reranking.

## Configs

| config | hit@1 | hit@3 | hit@5 | hit@8 | recall@5 | recall@8 | mrr | latency p50 / p95 ms |
|---|---|---|---|---|---|---|---|---|
| R0 | 0.725 [0.575, 0.850] | 0.850 [0.725, 0.950] | 0.900 [0.800, 0.975] | 0.950 [0.875, 1.000] | 0.887 [0.787, 0.975] | 0.950 [0.875, 1.000] | 0.808 [0.701, 0.904] | 236 / 446 |
| R4-10-int8 | 0.825 [0.700, 0.925] | 0.900 [0.800, 0.975] | 0.950 [0.875, 1.000] | 0.950 [0.875, 1.000] | 0.938 [0.863, 1.000] | 0.950 [0.875, 1.000] | 0.874 [0.779, 0.950] | 3907 / 8957 |

- R0: dense bge-m3 (baseline)
- R4-10-int8: dense top 10 reranked by bge-reranker-v2-m3 (dynamic int8)

## Choice (rule fixed before the run)

Qualifies: p95 <= 3000 ms and MRR - R0 with a paired 95% CI above 0; then highest MRR, then lower p95; none qualifies -> R0.

| config | p95 <= 3 s | MRR CI above 0 |
|---|---|---|
| R4-10-int8 | no | yes |

**Choice: R0** (no R4 config qualifies; R0 is kept).

## Against R0 (same questions): mean difference [paired bootstrap 95% CI]

| pair | hit@1 | hit@3 | hit@5 | hit@8 | recall@5 | recall@8 | mrr |
|---|---|---|---|---|---|---|---|
| R4-10-int8 - R0 | +0.100 [-0.025, +0.225] | +0.050 [+0.000, +0.125] | +0.050 [+0.000, +0.125] | +0.000 [+0.000, +0.000] | +0.050 [+0.000, +0.125] | +0.000 [+0.000, +0.000] | +0.066 [+0.002, +0.134] |

## Recall@5 of R4 against Recall@8 of R0 (5 clauses to the model instead of 8)

| config | Recall@5 | R0 Recall@8 | difference [paired 95% CI] |
|---|---|---|---|
| R4-10-int8 | 0.938 [0.863, 1.000] | 0.950 [0.875, 1.000] | -0.013 [-0.037, +0.000] |

## Questions that change against R0

- R4-10-int8, hit@8: miss → hit: none; hit → miss: none
- R4-10-int8, hit@1: miss → hit: dir-05, par-01, par-16, mul-05, mul-13; hit → miss: par-03

## Latency per stage (ms, per question)

| stage | p50 | p95 |
|---|---|---|
| embed_ms | 219.3 | 424.3 |
| dense_ms | 12.6 | 20.8 |
| rerank_R4-10-int8_ms | 3603.9 | 8340.3 |

## Machine memory during the run (sampled every 0.5 s)

| | value |
|---|---|
| memory total (MB) | 7788 |
| available at start / lowest (MB) | 5778 / 2466 |
| swap total (MB) | 2048 |
| swap used at start / highest (MB) | 1209 / 1386 |
| pages swapped in / out during loading | 43 / 14180 |
| pages swapped in / out during the timed questions | 2099 / 31538 |
| samples | 566 |

## Memory (resident set of the process, MB)

| after loading | RSS |
|---|---|
| start | 265 |
| law chunks | 282 |
| embedding model | 744 |
| reranker int8 | 3542 |
| peak (VmHWM) | 4941 |

Load time (s): embedding model 19.9, reranker int8 69.7.

R0 check: R0 top 8 equals the ranking recorded by run 20261225-dev-baseline for 47 questions, differs for 0.

Machine: x86_64, 8 logical CPUs visible to the container
