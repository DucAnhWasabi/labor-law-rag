# 0011. Measurement v2: required points, per-point judge, faithful = what is said

- Status: accepted
- Date: 2026-12-25

## Context

Several problems showed in the dev baseline (`eval/runs/20261225-dev-baseline/`):

- The v1 judge chose correct, partial or incorrect against a free-text reference
  answer. "Partial" mixed two different failures: a point left out and a minor point
  stated wrongly. Nothing in the dataset said which points an answer has to state.
- The v1 `faithful` criterion asked whether every claim is supported. Graders could
  read that as "says everything the clauses say", which punishes omissions twice.
- Criterion 3 on the blind grading page was labelled "Số Điều/Khoản trong lời văn khớp
  nội dung?" and shown next to the citation list. The human graded the citation list;
  the judge graded the numbers written in the answer text (human/notes.md).
- The report lacked some headline numbers: Hit@k, MRR, refusals, p50/p95 latency and
  mean tokens were not in one place.

## Decision

- **Dataset v2** (`eval/datasets/qa_v2.jsonl`): v1 is kept unchanged. v2 has the same
  items and adds two fields, `required_points[]` and `optional_points[]`.
  - Rule, the same for dev and test: a point is required if, without it, the asker
    could misunderstand a right or an obligation. In practice, the required points are
    the direct answer and every condition, limit, exception, or accompanying right or
    obligation of the asker's situation.
  - Optional points: who agrees on the details; computation bases that do not change
    the answer; historical repeal; the other party's rights against third parties;
    variants outside the stated situation.
  - Refusal items (near_scope, off_topic) have no points.
  - Validation: an answerable item needs at least one required point; points must be
    non-empty and unique.
  - `dataset.default_path` now returns v2. The schema is detected per item: a line
    with point fields is v2.
- **Provenance of the points:** the assistant drafted them from the v1
  reference-answer wording (96 items: dev 89 required / 7 optional, test 87 / 8), not
  from model answers. The assistant had seen the dev model answers during the 2B
  failure analysis, so dev points could still be shaped by that. The same rule was
  applied to test, whose answers were never generated. Every item is `verified=false`
  until the user accepts it on the review page. That page and the CLI show and edit
  the points; accepting stays the only way to set `verified`.
- **Judge v2** (`judge.py`, `JUDGE_VERSION = 2`):
  - The judge returns one status per required point (covered / missing / wrong). It
    also returns `wrong_claims` (other things the answer states that contradict the
    reference, an optional point or the given clauses), `unsupported_claims` (things
    the answer states that the cited clauses do not support), and `references_match`.
    Fewer or more point verdicts than required points is a schema error, retried once.
  - Correctness is computed in code, not chosen by the judge:
    - correct: all points covered and nothing wrong;
    - partial: a point missing, nothing wrong;
    - incorrect: a point wrong, or any wrong claim.
  - The old numeric score (1 / 0.5 / 0) is kept. A new metric, `required_coverage`
    (covered / required per question), is added.
  - Faithful = no unsupported claim. Only what the answer says is checked, so a
    missing point is never a faithfulness error.
  - Amended by ADR 0012: faithfulness is judged against every clause given to the
    model, extra claims are sorted "unsupported" / "wrong", and citation support is a
    separate metric.
  - The runner refuses a judged run on a v1 dataset. Old runs keep their v1 verdicts;
    regrading the baseline with v2 is step G0 of stage 3B.
- **Blind grading page:**
  - It reads the dataset recorded in the run's `config.json`, no longer a hard-coded
    qa_v1.
  - For a v2 item it shows the points and uses the v2 correctness labels.
  - Criterion 3 is now "Số Điều/Khoản viết trong câu trả lời", with options Khớp /
    Không khớp / Không nhắc.
  - The faithful labels say that a missing point does not count.
- **Report:** a summary table at the top gives:
  - Hit@1/3/5/8, Recall@5/8, MRR;
  - correct refusal for near_scope and off_topic, and false refusal;
  - latency p50/p95 (live answers, pacing excluded);
  - mean answer tokens per question and mean judge tokens per graded question.

## Consequences

- Correctness now says which point was missed or wrong, and partial means only
  "something left out".
- v1 and v2 scores are not comparable. Comparisons in stage 3 regrade every
  configuration with judge v2, the baseline included.
- The judge's output is longer (one note per point), which costs output tokens under
  Groq's 1000 output-tokens-per-minute limit. Resume judge errors as before
  (`JUDGE_REQUESTS_PER_MINUTE=1`).
- The fake LLM returns an empty point list, so offline tests of the judge use scripted
  outputs.

## Review of the qa_v2 points (2026-12-25)

The user asked the assistant to verify qa_v2 itself ("Tự động duyệt qa_v2 cho tôi")
instead of reviewing it on the web page. So no human reviewed the points. The
assistant who drafted them also verified them.

- Before accepting, the assistant re-read every answerable item against the rule and
  its reference answer, and edited nothing.
- Kept as drafted, with a note:
  - mul-14: the point "both are at least 45 days" overlaps the two points after it.
    An answer that states those two also states it, so the grade is unaffected.
  - par-14: the 6th-month threshold for remote areas is optional, because the asker
    does not say where they work.
- All 96 items were accepted through `ReviewStore.accept`; the times are in
  `qa_v2.review.json`. `qa_v2.draft.jsonl` equals the verified file, 0 items edited.
- Consequence: the points carry the assistant's reading of the reference answers,
  including any bias from having seen the dev model answers. Scores under judge v2
  measure agreement with that reading. A later human review can still change the
  points (the review page works on qa_v2); runs graded before such a change must then
  be regraded.
