# Retrieval experiment 20261225-retrieval-dev

- produced by `python -m app.evaluation.retrieval_eval --split dev` (dataset datasets/qa_v1.jsonl, sha256 69b063321e4a)
- git commit: 42488b71d28b840b715decf300cdc29cc7e8f933; dirty: True
- 40 answerable verified dev questions; top 8 kept per config; no LLM call
- embedding bge-m3:BAAI/bge-m3@5617a9f61b028005a4858fdac845db406aefb181; reranker bge-reranker-v2-m3:BAAI/bge-reranker-v2-m3@953dc6f6f85a1b2dbfca4c34a2796e7dde08d41e

Mean [bootstrap 95% CI].

## Configs

| config | hit@1 | hit@3 | hit@5 | hit@8 | recall@5 | recall@8 | mrr | latency p50 / p95 ms |
|---|---|---|---|---|---|---|---|---|
| R0 | 0.725 [0.575, 0.850] | 0.850 [0.725, 0.950] | 0.900 [0.800, 0.975] | 0.950 [0.875, 1.000] | 0.887 [0.787, 0.975] | 0.950 [0.875, 1.000] | 0.808 [0.701, 0.904] | 406 / 2415 |
| R1 | 0.650 [0.500, 0.800] | 0.800 [0.675, 0.925] | 0.875 [0.775, 0.975] | 0.925 [0.825, 1.000] | 0.825 [0.713, 0.925] | 0.881 [0.787, 0.963] | 0.729 [0.610, 0.842] | 8 / 27 |
| R2 | 0.775 [0.650, 0.900] | 0.875 [0.775, 0.975] | 0.900 [0.800, 0.975] | 0.950 [0.875, 1.000] | 0.875 [0.775, 0.963] | 0.919 [0.831, 0.988] | 0.838 [0.735, 0.929] | 413 / 2442 |
| R3 | 0.875 [0.775, 0.975] | 0.925 [0.825, 1.000] | 0.975 [0.925, 1.000] | 0.975 [0.925, 1.000] | 0.963 [0.900, 1.000] | 0.969 [0.912, 1.000] | 0.907 [0.821, 0.980] | 29403 / 46287 |

- R0: dense bge-m3 (baseline)
- R1: BM25, Vietnamese word segmentation (pyvi)
- R2: hybrid: RRF(k=60) of R0 and R1, depth 50 each
- R3: R2 + bge-reranker-v2-m3 on the top 30

**Best by the fixed rule** (Recall@8, then MRR, then p50 latency): **R3**.

## Pairwise (same questions): mean difference [paired bootstrap 95% CI]

| pair | hit@1 | hit@3 | hit@5 | hit@8 | recall@5 | recall@8 | mrr |
|---|---|---|---|---|---|---|---|
| R1-R0 | -0.075 [-0.225, +0.075] | -0.050 [-0.175, +0.075] | -0.025 [-0.125, +0.050] | -0.025 [-0.125, +0.050] | -0.062 [-0.150, +0.019] | -0.069 [-0.163, +0.025] | -0.079 [-0.189, +0.029] |
| R2-R0 | +0.050 [-0.050, +0.150] | +0.025 [+0.000, +0.075] | +0.000 [+0.000, +0.000] | +0.000 [-0.075, +0.075] | -0.013 [-0.037, +0.000] | -0.031 [-0.094, +0.013] | +0.030 [-0.023, +0.091] |
| R3-R0 | +0.150 [+0.025, +0.275] | +0.075 [+0.000, +0.175] | +0.075 [+0.000, +0.175] | +0.025 [+0.000, +0.075] | +0.075 [+0.013, +0.163] | +0.019 [+0.000, +0.056] | +0.099 [+0.023, +0.184] |
| R3-R2 | +0.100 [+0.025, +0.200] | +0.050 [+0.000, +0.125] | +0.075 [+0.000, +0.175] | +0.025 [+0.000, +0.075] | +0.087 [+0.025, +0.175] | +0.050 [+0.000, +0.113] | +0.069 [+0.017, +0.133] |

## Questions that change

- R1-R0, hit@8: miss → hit: mul-02; hit → miss: par-04, par-26
- R1-R0, hit@1: miss → hit: dir-05, par-16, mul-05, mul-13; hit → miss: dir-09, par-02, par-03, par-12, par-17, par-21, mul-01
- R2-R0, hit@8: miss → hit: mul-02; hit → miss: par-26
- R2-R0, hit@1: miss → hit: dir-05, par-16, mul-13; hit → miss: par-03
- R3-R0, hit@8: miss → hit: mul-02; hit → miss: none
- R3-R0, hit@1: miss → hit: dir-05, par-01, par-16, par-23, mul-02, mul-05, mul-13; hit → miss: par-03
- R3-R2, hit@8: miss → hit: par-26; hit → miss: none
- R3-R2, hit@1: miss → hit: par-01, par-23, mul-02, mul-05; hit → miss: none

## Latency per stage (ms, per question)

| stage | p50 | p95 |
|---|---|---|
| embed_ms | 395.7 | 2353.3 |
| dense_ms | 34.0 | 61.7 |
| bm25_ms | 7.9 | 26.6 |
| fuse_ms | 0.1 | 0.2 |
| rerank_ms | 29084.2 | 43845.2 |

## Memory (resident set of the process, MB)

| after loading | RSS |
|---|---|
| start | 68 |
| law chunks | 84 |
| BM25 index (pyvi) | 121 |
| embedding model | 753 |
| reranker | 1133 |
| peak (VmHWM) | 3740 |

Load time (s): BM25 index 2.2, embedding model 24.9, reranker 168.4.

R0 check: R0 top 8 equals the ranking recorded by run 20261225-dev-baseline for 47 questions, differs for 0.
