# 0017. Final configuration, the evaluation freeze and the single test run

- Status: accepted
- Date: 2026-12-27

## Context

- **No candidate was accepted.**
  - G1 (ADR 0015) and G3 (ADR 0016) both failed their acceptance rules, which were fixed before each run.
  - The retrieval comparison (ADR 0013) changed nothing in /ask.
- **The user ended both lines of experiments.** The test split has never been run, and the numbers it gives are worth something only if nothing is tuned after they are seen.

## Decision

### Final configuration

- **The configuration:** R0 dense retrieval (bge-m3, top-k 8), the G0 answer prompt (`ANSWER_PROMPT=v1`, `ANSWER_VERIFY=false`), judge v3, near_scope judge v1.
- **The dataset:** qa_v3, as it stands at the freeze.

### Freeze

1. Commit, and record the freeze with `python -m app.evaluation.freeze write`. The file `eval/freeze/eval-freeze-v1.json` holds:
   - the qa_v3 sha256 and its verified item counts;
   - the sha256 of the answer prompt, judge v3 and the near_scope judge;
   - every setting a run pins, and the code commit.
2. The same file records every run made before it: its split, and how many test ids its records hold. The script refuses to write the freeze if any run holds a test id.
3. Commit the freeze file and tag that commit `eval-freeze-v1`.

### The test run

- **Run once:** `python -m app.evaluation.run --split test --allow-test`, with one fixed run id.
- **Resuming:** when the quota runs out, resume with the same run id. Only missing items are run, and `run.py` refuses to resume if any pinned value changed.
- **Check:** `python -m app.evaluation.freeze check --run-id ID` compares the run with the freeze.
- **Not contaminated:** a test answer should never come from the answer cache. Every test answer must be a live call.
- **After the results are seen:** no change to code, prompt, gold or judge. A wrong label found then goes to the limitations, not into the dataset.

### Human check of the test run

- **The sample** (`python -m app.evaluation.human export-by-type`): blind mode B grading.
  - 12 answerable items, drawn at random and stratified by type. The judge is not read.
  - Every near_scope item the system answered.
- **Not printed:** judge scores stay unprinted until the user has graded the sample.

## Consequences

- The test numbers describe the final configuration as it was frozen.
- Grading is still noisy:
  - The judge varies between runs (G0 par-25 under the v3 upgrade).
  - Judge v3 gave one verdict with an empty explanation (G1 par-12).
  - The user agrees with the judge on 14 of 18 dev points.
- These are limits of the measurement. They are not fixed after the test run.
