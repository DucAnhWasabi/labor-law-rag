# 0012. Question-by-question review pages (quiz_web)

- Status: accepted
- Date: 2026-12-25

## Context

The review page (ADR 0010) and the blind grading page show a whole item and ask
several things at once. The user asked for a quiz-like flow:
- one short question per screen;
- big buttons and keys 1-4;
- each choice saved at once, then the next question;
- a back button.

The flow serves two purposes: reviewing the qa_v2 points by hand (they were verified
only by the assistant, ADR 0011), and grading answers without having to decide a
verdict.

## Decision

- **Page:** `app/evaluation/quiz_web.py`, Streamlit, local only (same launcher and guard
  as ADR 0010). Two modes:
  - `points`: mode A, port 8503;
  - `answers --run-id`: mode B, port 8504.
- **Buttons:** the shortcuts are Streamlit's own `st.button(shortcut=...)`; no
  JavaScript is injected.
- **Logic** sits in two modules without Streamlit, both tested:
  `points_review.py` (mode A) and `quiz_grade.py` (mode B).
- **Saving and back:** every answer is an entry with a global sequence number.
  - The state shown is always derived from the saved entries.
  - "Back" deletes the newest entry, so it works across items and after a restart.
    The ReviewStore undo stack lives in memory and would not survive a restart.
- **Mode A (points):**
  - The entries go to the dataset's review progress file (`points_review` per item,
    through `ReviewStore`, so writes stay atomic and validated).
  - Points are shown one at a time, in an order shuffled per item (seeded by the id).
    The order does not reveal which list a point is on. The assistant's proposal is
    shown only after the choice; if the two differ, the reviewer picks which to keep.
  - The item's lists are rebuilt from the decisions only when every point is decided
    and the "missing point?" question is answered.
  - `points_verified_by` (a new v2 field: `assistant` | `human` | empty) becomes
    `human` only if no point is "unsure". Unsure points keep the proposal, and the
    item comes back after all others.
  - Highlighting: a sentence of the item's clauses is highlighted only when it holds
    at least 75% of the point's words and every number in it, and no other sentence
    comes within 0.15 of its score. Otherwise nothing is highlighted, and the page
    says so.
- **Mode B (answers):**
  - The entries go to `human/quiz_grades.json` of the run. The judge's verdict is
    never shown.
  - The items are the sample's `ids`, plus `refusal_ids`: `human export --refusals N`
    now also draws refused answers.
  - Correctness is computed with `judge.correctness_of`:
    - "Có nhưng thiếu" counts as missing;
    - faithful: no → true, yes → false, unsure → undecided.
- **Hints:** the examples in the hints are hypothetical, marked as such. They are not
  law text and are not taken from the eval set.

## Consequences

Two differences from judge v2 remain, because the requested questions define them:

- Step 2 of mode B asks about the clauses **given to the model** (the retrieved
  context). Judge v2's `unsupported_claims` is checked against the **cited** clauses.
- Mode B asks no separate question about wrong claims outside the required points, so
  they do not enter the human verdict. Judge v2 counts them.

Agreement between this page and judge v2 is therefore not like for like on those two
points, until one side is aligned with the other.
