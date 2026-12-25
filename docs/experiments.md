# Experiments

This file collects what was tried and what came out of it, including results that
were not good. Every number below is copied from a report written by a script that
was actually run. Each section names that script, its run directory and the dataset.
All runs use the **dev split** only. The test split has not been run.

Unless a section says otherwise: as_of 2026-12-24, 40 answerable dev questions,
mean [bootstrap 95% CI] with 10 000 resamples and seed 20261224. Differences are
paired, on the same questions.

## 1. Retrieval (ADR 0013)

### R0-R3: dense, BM25, hybrid, full reranker

- **Script:** `python -m app.evaluation.retrieval_eval --split dev`
- **Run:** `eval/runs/20261225-retrieval-dev/` (dataset qa_v1, git 42488b7, dirty tree)
- **Configs:**
  - R0 is dense bge-m3 (cosine, top 8);
  - R1 is BM25 over pyvi-segmented text;
  - R2 is RRF (k=60) of R0 and R1;
  - R3 takes the top 30 of R2 and reranks them with bge-reranker-v2-m3.
- No LLM is called.

| config | Hit@1 | Recall@8 | MRR | latency p50 / p95 ms |
|---|---|---|---|---|
| R0 dense | 0.725 | 0.950 | 0.808 | 406 / 2415 |
| R1 BM25 | 0.650 | 0.881 | 0.729 | 8 / 27 |
| R2 hybrid RRF | 0.775 | 0.919 | 0.838 | 413 / 2442 |
| R3 R2 + reranker (30 candidates) | 0.875 | 0.969 | 0.907 | 29403 / 46287 |

**What we found:**
- **BM25 alone is worse than dense on every metric.**
- **Hybrid gives no clear gain.** For R2 − R0, every CI contains 0: Recall@8 −0.031 [−0.094, +0.013] and MRR +0.030 [−0.023, +0.091]. Recall@8 is even a little lower. R2 is not adopted.
- **The full reranker helps ranking but is far too slow.**
  - R3 − R0: Hit@1 +0.150 [+0.025, +0.275], MRR +0.099 [+0.023, +0.184].
  - Reranking 30 candidates per question takes p50 29 s (the rerank stage alone is 29 084 ms), on a CPU shared with other containers.
  - Peak RSS was 3740 MB.
  - That latency is not usable for /ask, so R3 is not adopted.

### R4: fewer candidates reranked, full precision and int8

- **Script:** `python -m app.evaluation.retrieval_r4 --split dev`
- **Run:** `eval/runs/20261225-retrieval-r4-dev/` (dataset qa_v2, whose gold is identical to qa_v1; git eb82d52, clean tree; 4 torch threads)
- **Configs:**
  - R4-N reranks the dense top N (N = 10, 15, 20) with the same reranker;
  - the `-int8` variants use torch dynamic int8 quantization of the Linear layers.
- **Selection rule:** fixed in code at commit 290073b, before the run.
  - A config qualifies if its p95 for embedding + dense search + its own reranking is ≤ 3000 ms, **and** the paired MRR difference against R0 has a 95% CI lower bound above 0.
  - Among qualifying configs, take the highest MRR, then the lower p95.
  - If none qualifies, keep R0.

| config | Hit@1 | Recall@5 | Recall@8 | MRR | MRR − R0 [CI] | p50 / p95 ms |
|---|---|---|---|---|---|---|
| R0 | 0.725 | 0.887 | 0.950 | 0.808 | — | 6233 / 15290 |
| R4-10 | 0.850 | 0.950 | 0.950 | 0.890 | +0.082 [+0.015, +0.152] | 13277 / 28943 |
| R4-15 | 0.850 | 0.950 | 0.950 | 0.883 | +0.076 [+0.011, +0.144] | 17341 / 29912 |
| R4-20 | 0.875 | 0.956 | 0.956 | 0.908 | +0.101 [+0.024, +0.185] | 22321 / 37061 |
| R4-10-int8 | 0.825 | 0.938 | 0.950 | 0.874 | +0.066 [+0.002, +0.134] | 9478 / 22709 |
| R4-15-int8 | 0.825 | 0.912 | 0.950 | 0.868 | +0.060 [−0.002, +0.127] | 11654 / 24342 |
| R4-20-int8 | 0.850 | 0.894 | 0.931 | 0.885 | +0.078 [+0.004, +0.163] | 14880 / 26906 |

**Result: no config meets p95 ≤ 3 s, so R0 is kept.**
- **The reranking stage alone is already over budget.**
  - The fastest config, R4-10-int8, has a rerank-stage p50 of 3437 ms and a p95 of 8679 ms.
  - So the outcome does not depend on the embedding latency, which was unusually slow in this run (see the caveat below).
  - Every config except R4-15-int8 met the MRR condition.
- **Sending 5 clauses instead of 8.** We compared the Recall@5 of each R4 config with the Recall@8 of R0 (0.950):
  - R4-10 and R4-15 tie it at +0.000 [+0.000, +0.000];
  - R4-20 is +0.006 [+0.000, +0.019];
  - the int8 configs lose −0.013, −0.037 and −0.056.
- **Question-level changes at Hit@1.**
  - The full-precision R4 configs move dir-05, par-01, par-16, par-23, mul-05 and mul-13 from miss to hit. R4-20 also adds mul-02.
  - Every R4 config loses par-03.
  - Only R4-20 (both variants) brings mul-02's gold into the top 8. R4-20-int8 drops par-26 from the top 8.
- **int8 did not pay off.**
  - It roughly halves rerank time, but costs ranking quality.
  - RSS after loading the int8 copy rose from 1058 to 3822 MB, because both reranker copies were in the process. Peak RSS was 5464 MB.
  - Loading took 24.3 s, against 7.5 s for full precision.
- ONNX export was not tried.

**The earlier R4 latencies are suspected to have been measured short of RAM.**
- In the six-config run, embedding the query took p50 6429 ms and p95 15 272 ms. The R0-R3 run measured p50 396 ms and p95 2353 ms for the same model.
- That process held bge-m3 and both reranker copies, with a peak RSS of 5464 MB on a 7.6 GB machine shared with other containers.
- So the latencies of that run, R0 included, should not be taken at face value.

### R4-10-int8 measured again, alone

- **Script:** `python -m app.evaluation.retrieval_r4 --split dev --configs R4-10-int8`
- **Run:** `eval/runs/20261225-retrieval-r4-int8-dev/` (git 4c81b93, clean tree)
- **Setup:** the process loads only bge-m3 and the int8 reranker. Machine memory and swap are sampled every 0.5 s.
- **The same rule as above applies.**

| config | Hit@1 | Recall@5 | MRR | MRR − R0 [CI] | p50 / p95 ms |
|---|---|---|---|---|---|
| R0 | 0.725 | 0.887 | 0.808 | — | 236 / 446 |
| R4-10-int8 | 0.825 | 0.938 | 0.874 | +0.066 [+0.002, +0.134] | 3907 / 8957 |

| stage | p50 ms | p95 ms |
|---|---|---|
| embed | 219 | 424 |
| dense search | 13 | 21 |
| rerank, 10 candidates, int8 | 3604 | 8340 |

**Result: still R0.**
- **Embedding is back to normal.** p50 219 ms, against 6429 ms in the six-config run. That supports the RAM explanation for the embedding times of the first run.
- **The rerank stage alone is still over 3 s.** Its p50 of 3604 ms and p95 of 8340 ms are close to the first run's 3437 / 8679 ms. So the reranker is slow on this CPU whatever the memory.
- **Swap was not idle.**
  - Swap used rose from 1209 to 1386 MB (of 2048 MB). It was already in use before the run started, by other processes.
  - During the timed questions, 2099 pages were swapped in and 31 538 out. Lowest available memory: 2466 of 7788 MB.
  - Peak RSS of the process: 4941 MB (bge-m3 plus the int8 copy, which is made from a full-precision load).
  - So some memory pressure remained, and an unshared machine might rerank faster. But the 3 s budget is missed by a factor of almost 3 at p95.

## 2. Generation baseline G0 (ADR 0012)

- **Script:** `python -m app.evaluation.run --split dev`
- **Run:** `eval/runs/20261225-g0-dev/` (dataset qa_v2, judge v2 = qwen/qwen3.8-27b)
- **Setup:**
  - The answers are the cached baseline answers from openai/gpt-oss-120b, with R0 retrieval.
  - No live answer call was made, so no answer latency was measured.
  - All 47 dev items are graded (40 answerable, 7 refusal items).

| metric | value |
|---|---|
| correctness | 0.800 [0.713, 0.875] |
| fully correct | 0.625 [0.475, 0.775] |
| required-point coverage | 0.808 [0.719, 0.890] |
| faithful (no unsupported or wrong extra claim) | 0.950 [0.875, 1.000] |
| citation support | 0.925 [0.850, 1.000] |
| citation precision / recall | 0.904 / 0.950 |
| false refusal | 0.000 |

By question type, correctness was:
- direct: 0.900 (n=15);
- paraphrase: 0.800 (n=15);
- multi_chunk: 0.650 (n=10).

We grouped the 15 answers that were not fully correct by cause. This grouping was done by hand, from the judge notes and the context each answer was given.
- **2 are retrieval misses:** the gold clause was not in the context.
  - mul-02: Điều 124 was not retrieved.
  - par-25: d175-k1 was missing.
- **13 had the gold clause in the context, but the answer left out required points.** The omissions were:
  - conditions or scope;
  - a companion limit;
  - a procedure or consequence.
- This is the target of G1, which has not been done yet.

**Judge v2 has not been verified by a human.**
- Every judge number in this file (correctness, coverage, faithful, citation support, and the near_scope classes) is the judge model's alone.
- The only human grading of G0 answers (quiz mode B, 17 answered items) is marked invalid and not used anywhere: all 82 choices were option 1, made in about 3.5 minutes. The file is `eval/runs/20261225-g0-dev/human/quiz_grades.json`, and ADR 0015 records why.

## 3. Refusal on near_scope questions (ADR 0014)

- **Script:** `python -m app.evaluation.run --split dev --dataset ../eval/datasets/qa_v3.jsonl`
- **Run:** `eval/runs/20261225-g0-dev-v3/` (dataset qa_v3, G0 configuration: R0 retrieval, baseline prompt)
- **Questions:**
  - qa_v3 adds 9 dev near_scope questions that the user confirmed in mode C to be unanswerable from the Code, to the 4 near_scope questions already in the dev split.
  - The 47 older items were answered from cache and are identical to G0.

| metric | value |
|---|---|
| correct refusal, near_scope | 0.692 [0.462, 0.923] (n=13) |
| correct refusal, off_topic | 1.000 (n=3) |
| false refusal | 0.000 |

**Wrongly answered (4 of 13).**
- The system answered nsc-05, nsc-12, nsc-13 and nsc-20 instead of refusing.
- In each case it applied a nearby general clause to a situation the Code does not settle directly. For example, nsc-13 applies the Điều 35 notice periods to seafarers.
- Of the 9 new questions, 8 were refused correctly; nsc-20 was answered. Of the 4 older ones, only nsc-14 was refused.

**Limit.** The sample is small (n=13), so the CI is wide. These numbers are the baseline that G1-G3 must keep or improve.

## Not done yet

- G1-G3: the generation changes.
- A full eval of the best retrieval configuration with the best generation configuration.
- Any run on the test split.
