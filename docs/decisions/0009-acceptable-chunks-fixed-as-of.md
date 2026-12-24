# 0009. Acceptable chunks and a fixed eval date

- Status: accepted
- Date: 2026-12-24

## Context
Gold is clause-level (ADR 0008). Many questions have clauses that are correct and
related but not required (a cross-referenced clause, the other side of a two-sided
rule). Citing one counted against citation precision. Separately, runs used today's
date as `as_of`, so the same dataset could score differently once a later amendment
takes effect.

## Decision
- Dataset field `acceptable_chunks[]` (empty for near_scope / off_topic, never
  overlapping `gold_chunks`). Citation precision counts a cited chunk as correct if it
  is gold or acceptable; citation recall and all retrieval metrics use gold only.
- The review CLI edits gold and acceptable lists (`g+`, `g-`, `c+`, `c-`), changes the
  type (`t`) with the constraints re-checked (refusal types: no gold/acceptable; other
  types: at least one gold) and never changes the dev/test split; a test item may not
  get smoke gold. It finds clauses by keyword (accents optional) or Điều number.
  Edits reset `verified`; only the accept command sets it.
- Every eval run uses `as_of = 2026-12-24` (`EVAL_AS_OF` in `app/evaluation/run.py`),
  stored in `config.json`; a run is not resumed under another date.

## Consequences
- Precision no longer punishes correct extra citations that review marked acceptable;
  it still punishes unrelated ones.
- Results stay comparable across days. Measuring a later version of the law needs a
  new `EVAL_AS_OF` and a new run.
