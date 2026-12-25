# 0013. Retrieval experiment: BM25, hybrid RRF, reranker (stage 3C)

- Status: accepted
- Date: 2026-12-25

## Context

Stage 3C compares retrieval methods without changing generation. The user's spec:
R1 BM25 with Vietnamese word segmentation, R2 hybrid by RRF, R3 R2 + bge-reranker-v2-m3.
Latency and RAM must be recorded. The comparison must be paired on the same questions,
with a bootstrap, and must list the questions that change. Only the best configuration
later gets a full eval run, together with the best generation configuration.

## Decision

- **No LLM call.** `python -m app.evaluation.retrieval_eval --split dev` ranks each
  question with four configs and scores each config's top 8 (the context size of /ask):
  - R0: dense bge-m3, exact cosine in pgvector. This is the baseline.
  - R1: BM25 over `embed_text`, the same text the dense side embeds.
    - Words are segmented with pyvi (a CRF segmenter from PyPI, in the `lexical`
      extra), then lower-cased; punctuation is dropped.
    - No stop words, no stemming. k1 = 1.2 and b = 0.75 are the usual defaults; they
      were not tuned on the eval set.
  - R2: reciprocal rank fusion of R0 and R1, k = 60 (from the RRF paper), each ranking
    cut at depth 50. Only ranks are used, so cosine and BM25 scores never have to share
    a scale.
  - R3: the top 30 of R2 reranked by BAAI/bge-reranker-v2-m3, pinned at commit
    953dc6f6f85a1b2dbfca4c34a2796e7dde08d41e (huggingface.co). It sits behind
    `RerankerProvider` (`RERANKER_PROVIDER=bge-reranker-v2-m3`,
    `RERANKER_MODEL_REVISION`). Pairs are truncated at 1024 tokens.
  - Every number above (depths, pool size, k) was fixed before the run and not changed
    after seeing results.
- **Dataset.** The run reads qa_v1.jsonl:
  - its gold chunks, splits and verified flags are identical to qa_v2 (checked);
  - it is frozen, while qa_v2 is being reviewed by hand.

  Only the dev split was run.
- **Metrics.** Each config gets Hit@1/3/5/8, Recall@5/8 and MRR on the answerable
  verified questions, with a bootstrap 95% CI (10 000 resamples, seed 20261224).
- **Comparisons.**
  - Pairs: R1, R2 and R3 against R0, and R3 against R2.
  - For each pair: the mean per-question difference, with a paired bootstrap CI.
  - The questions that go from a miss to a hit, and from a hit to a miss, on Hit@8 (the
    gold clause reaches the model's context) and on Hit@1.
- **Latency and RAM.**
  - Latency is timed per stage: embedding, dense search, BM25, fusion, reranking. A
    config's latency is the sum of its own stages.
  - RAM is the resident memory of the process after each component loads, plus the
    peak, read from /proc. The run takes place in the api container.
- **Choosing the best config.** The rule was fixed before the run: highest Recall@8,
  then MRR, then lower p50 latency. With about 40 questions, the CIs show whether a
  difference is distinguishable from noise. The rule picks a config either way, and
  the report states both.
- **Sanity check.** R0's top 8 is compared with the ranking recorded by the baseline
  answer run (20261225-dev-baseline), which used the same index.

## Consequences

- Results: `eval/runs/20261225-retrieval-dev/report.md`. This ADR copies no numbers.
- The run's `git_dirty` is true. The only uncommitted files were qa_v2.jsonl and
  qa_v2.review.json, which were under hand review; the run does not read them.
- Latency was measured on a desktop CPU shared with other running containers, in
  Docker. It compares the configs with one another; it is not a production figure.
- /ask still uses dense retrieval. Wiring the chosen config into the pipeline, and its
  full eval run, come after the generation steps (3B), as the spec orders.
- BM25 adds a pyvi dependency (with scikit-learn and python-crfsuite) to the image.
- The reranker is about 2.3 GB on disk and adds CPU time per question. The report gives
  both.

## Addendum: R4, fewer candidates (2026-12-25)

R3 reranked 30 candidates per question: the top 30 of the RRF list (`RERANK_POOL`),
whose two inputs are each 50 deep. It was too slow for /ask. R4 tests the cheaper
variants the user asked for, again without any LLM call
(`python -m app.evaluation.retrieval_r4 --split dev`):

- **Candidates.** The dense top 10, 15 and 20, reranked by the same reranker. No BM25:
  R2 did not beat R0 clearly.
- **Precision.** Each pool size is run twice: once at full precision, and once with the
  same weights after torch dynamic int8 quantization of the Linear layers
  (`RERANKER_QUANTIZE=int8`). Quantizing needs no other download. An ONNX export was
  not tried: it would add onnxruntime and optimum to the image, while int8 already
  tests whether a lighter model keeps the ranking.
- **Timing.** A config's latency is embedding + dense search + its own reranking. Each
  reranker gets one untimed warm-up call. The run happens with no other heavy work
  of this project on the machine; the report states the machine.
- **Choice rule, fixed before the run** (in code before the run commit):
  - A config qualifies if its p95 retrieval latency is at most 3 s **and** its MRR
    beats R0's, with a paired bootstrap 95% CI whose lower bound is above 0.
  - Among qualifying configs: highest MRR, then lower p95.
  - If none qualifies, R0 stays.
- **Five clauses instead of eight.** The report also gives each R4 config's Recall@5
  against R0's Recall@8, paired, to see whether the model could get 5 clauses
  instead of 8.
