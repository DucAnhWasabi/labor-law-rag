# eval/

Evaluation datasets, runs and notes. Design: [ADR 0008](../docs/decisions/0008-evaluation-suite.md),
[ADR 0009](../docs/decisions/0009-acceptable-chunks-fixed-as-of.md),
[ADR 0010](../docs/decisions/0010-web-review-ui.md) (review UI),
[ADR 0011](../docs/decisions/0011-measurement-v2.md) (required points, judge v2),
[ADR 0012](../docs/decisions/0012-quiz-review-pages.md) (question-by-question pages).

Each line of a dataset: `id, question, type, gold_chunks[], acceptable_chunks[],
reference_answer, split, verified, notes`. `acceptable_chunks` are correct, related
clauses that are not required: citing one is not a precision error, leaving it out is
not a recall error; retrieval metrics use `gold_chunks` only. Every run applies the law
as of 2026-12-24 (stored in the run's `config.json`).

- `datasets/qa_v3.jsonl` - the dataset of the final runs: qa_v2 plus 20 near_scope
  questions, 16 of them kept (ADR 0014). Who checked what:
  [docs/evaluation.md](../docs/evaluation.md#2-who-checked-what).
- `datasets/qa_v2.jsonl` - the default dataset of every command: the 96
  items of v1 plus `required_points[]` and `optional_points[]` (ADR 0011). A point is
  required if, without it, the asker could misunderstand a right or an obligation.
  Points drafted and first verified by the assistant (ADR 0011), later reviewed by the
  user, except in 4 items. `qa_v2.draft.jsonl` is its frozen draft, `qa_v2.review.json`
  the review progress.
- `datasets/qa_v1.jsonl` - v1, kept unchanged (used by the 20261225 baseline). 100 draft questions (30 direct, 30 paraphrase,
  20 multi_chunk, 14 near_scope, 6 off_topic), split 50/50 dev/test per type.
  Drafted from the parsed clause text; `verified=false` until reviewed.
- `datasets/qa_v1.draft.jsonl` - frozen copy of the drafted questions. Never edit it:
  "edited" in the review statistics means "differs from this file".
- `datasets/qa_v1.dropped.jsonl` - questions dropped during review (created on the
  first drop).
- `datasets/qa_v1.review.json` - review progress per item: status (pending, deferred,
  verified, dropped), `reviewed_at`, `edited_at`, `edited` and `changed_fields`
  (created on the first review action).
- `runs/<run_id>/` - one directory per eval run: `config.json`, `results.jsonl`,
  `metrics.json`, `report.md` (versioned); `human/` holds the blind human grading
  (`sample.json`, `grades.json`, `agreement.md`).
- `cache/` - LLM answer and judge caches of batch runs (git-ignored).
- `candidates.md` - articles chosen as question sources and baseline observations.
- `results/` - scratch output (git-ignored).

Rule: any metric quoted anywhere in the repo must come from a script in this suite
that was actually run. Quote it with the run directory (which records the dataset
sha256, the git commit and the settings).

## Commands (from `backend/`)

```bash
python -m app.evaluation.split            # assign dev/test once (seed 20261224)
python -m app.evaluation.review_web       # web review UI on http://127.0.0.1:8501 (dev extra)
python -m app.evaluation.review           # same review in the terminal
python -m app.evaluation.quiz_web points [--dataset P] [--reopened]  # review points one by one (port 8503)
python -m app.evaluation.quiz_web answers --run-id ID --dataset ../eval/datasets/qa_v2.jsonl
                                          # grade sampled answers one question at a time (8504)
python -m app.evaluation.quiz_web near   # mode C: can the Code answer each drafted near_scope question of qa_v3? (port 8505)
python -m app.evaluation.near_review scan   # keyword table of the drafted near_scope questions -> qa_v3.near_scope.md
python -m app.evaluation.review --id par-03
python -m app.evaluation.run --split dev  # answer + judge verified dev questions
python -m app.evaluation.run --split dev --run-id 20261224-1200-dev   # resume
python -m app.evaluation.report --run-id 20261224-1200-dev            # recompute metrics
python -m app.evaluation.human export --run-id 20261224-1200-dev [--refusals 5]  # draw 20 judged answers (+5 refused)
python -m app.evaluation.human export --run-id ID --old-run OLD [--n-old 10]   # 10 graded before + 10 new (incl. answered refusal items)
python -m app.evaluation.grade_web --run-id 20261224-1200-dev         # grade them blind (browser)
python -m app.evaluation.human agreement --run-id 20261224-1200-dev   # human vs judge
python -m app.evaluation.human agreement --run-id 20261224-1200-dev --source quiz  # from quiz_web mode B
python -m app.evaluation.retrieval_eval --split dev   # R0-R3 retrieval experiment, no LLM (ADR 0013; needs bge-m3, pyvi, reranker)
python -m app.evaluation.retrieval_r4 --split dev     # R4: dense top 10/15/20 reranked, full precision and int8 (ADR 0013)
python -m app.evaluation.near_judge --run-id ID       # near_scope classes (ADR 0015); the runner calls it too
python -m app.evaluation.compare_gen --base G0 --candidate G1   # G1 acceptance rule (ADR 0015)
python -m app.evaluation.quiz_audit --run-id ID [--apply] [--reopen]   # timing audit of the quiz reviews (ADR 0015)
```

In Docker (needs the db with bge-m3 vectors ingested; the container has no `.git`):

```bash
docker compose run --rm -e GIT_COMMIT=$(git rev-parse HEAD) \
  -e LLM_TOKENS_PER_MINUTE=8000 -e LLM_REQUESTS_PER_MINUTE=10 \
  -e JUDGE_TOKENS_PER_MINUTE=8000 -e JUDGE_REQUESTS_PER_MINUTE=10 \
  api python -m app.evaluation.run --split dev
```

Judge settings are `JUDGE_*` in `.env` (see `.env.example`); the judge must be of a
different model family than `LLM_MODEL`. A daily quota stops the run with exit code 3;
rerun with the printed `--run-id` the next day. A resume may change only the pacing
(`*_TOKENS_PER_MINUTE`, `*_REQUESTS_PER_MINUTE`); Groq limits qwen/qwen3.8-27b to 1000
output tokens per minute, so resume judge errors with `JUDGE_REQUESTS_PER_MINUTE=1`.

The judge (v2) grades each required point, so a judged run needs a v2 dataset; on a v1
dataset pass `--no-judge`. Runs and reports use verified items only.

## Tags in `notes`

- `[smoke:Qn]` - one of the 6 smoke questions of `app.rag.smoke` (forced into dev)
- `[smoke-like:Qn]` - a close variant of smoke question n (forced into dev)
- `[candidates]` - from an article listed in `candidates.md`
- `[subject-confusable]` - employee vs employer can be mixed up
- `[amended YYYY-MM-DD]` - gold clause was amended with effect from that date
