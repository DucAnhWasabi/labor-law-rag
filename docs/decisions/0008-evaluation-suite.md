# 0008. Evaluation suite

- Status: accepted
- Date: 2026-12-24

## Context
Stage 2 needs numbers for retrieval, answers, citations and refusals that come from a
script run on a fixed dataset, not from impressions of six smoke questions. Retrieval
and the answer prompt stay as they are (stage-1 baseline); the suite measures them.
The answer model runs on Groq's free tier, so a run can hit the daily quota mid-way.

## Decision
- **Dataset** `eval/datasets/qa_v1.jsonl`, one JSON object per line: `id, question,
  type, gold_chunks[], reference_answer, split, verified, notes`. Types: `direct`,
  `paraphrase` (everyday wording), `multi_chunk` (answer needs 2+ clauses),
  `near_scope` (labour topic, but the Code gives no answer), `off_topic`. Questions
  and reference answers are drafted from the parsed clause text, never from memory,
  and start as `verified=false`. Tags in `notes` mark smoke questions
  (`[smoke:Qn]`), close variants (`[smoke-like:Qn]`), `eval/candidates.md` articles
  and subject-confusable questions (employee vs employer).
- **Split** (`app.evaluation.split`): 50/50 per type, seed 20261224, assigned once.
  Smoke questions and their variants (tag, or gold overlapping the smoke gold) are
  forced into dev, because they were looked at while building the pipeline.
  Re-splitting refuses to move items unless `--force`.
- **Review CLI** (`app.evaluation.review`): shows the question, the reference answer,
  the verbatim gold clauses, their neighbouring clauses and any clause the reference
  answer names outside the gold. Actions: accept, edit, drop (moved to
  `*.dropped.jsonl`), skip, quit; the dataset is saved after every action. Only
  `verified=true` items are scored.
- **Metrics** (`app.evaluation.metrics`, `report`):
  - Retrieval, on answerable types only: Hit@1/3/5/8, Recall@5/8 (share of gold
    chunks found), MRR, on the raw top-8 before the version rules.
  - Citations: precision (undefined when nothing is cited) and recall against gold.
  - Refusals: correct-refusal rate for `near_scope` and `off_topic` separately; the
    false-refusal rate on answerable types.
  - Text references: `ref_grounded`, the share of Điều/Khoản written in the answer
    text that point at a cited chunk (deterministic parser, `refs.py`), and the
    judge's `references_match` (does the content the answer gives a Điều/Khoản match
    that Điều/Khoản's text).
  - Judge: `correctness` (correct 1 / partial 0.5 / incorrect 0) against the
    reference answer, and `faithful` to the cited clauses.
  - Every metric: mean with a percentile bootstrap 95% CI (10 000 resamples, fixed
    seed), overall and per type. Undefined values are left out, never counted as 0.
- **Judge**: configured apart from the answer model (`JUDGE_*`), strict JSON schema,
  one schema retry. It must be of another model family (prefix table in
  `judge.py`); a same-family or unknown judge is refused. On 2026-12-24
  `GET /models` on Groq listed `openai/gpt-oss-120b`, `openai/gpt-oss-20b`,
  `openai/gpt-oss-safeguard-20b`, `qwen/qwen3.8-27b` among the chat models;
  `meta-models/muse-spark-open` answered 400 `model_terms_required`. The chosen judge
  is `qwen/qwen3.8-27b` (Alibaba); one request returned the headers
  `x-ratelimit-limit-requests: 100` and `x-ratelimit-limit-tokens: 8000`, matching the
  free-tier 100 requests/day and 8K tokens/min. It accepted `json_schema` with
  `strict: true` with and without `reasoning_effort: medium`.
- **Latency**: `pacing_wait_ms` is reported apart from `llm_ms` (the pacing wrapper
  returns its wait on the response; `llm_ms` excludes it; `total_ms` is wall time).
  Answers served from the cache are left out of latency statistics.
- **Runner** (`app.evaluation.run`): writes `config.json` (settings without secrets,
  dataset sha256, git commit, prompt hashes), `results.jsonl` (appended),
  `metrics.json` and `report.md` under `eval/runs/<run_id>/`. A daily quota stops
  the run with progress saved; the same `--run-id` resumes, refusing if the dataset,
  prompts or settings changed. Other API errors are recorded as errors, excluded from
  the metrics and retried on resume. The test split needs `--allow-test`.

## Consequences
- Numbers in docs can cite a run directory, its dataset hash and commit.
- Small dataset: dev has 50 questions, so the CIs are wide; per-type CIs wider still.
- The judge is itself a model; stage 2B measures its agreement with hand grading
  before its scores are trusted.
- Gold is clause-level. An answer citing a correct clause outside the gold counts
  against precision; review should add such clauses to the gold.
