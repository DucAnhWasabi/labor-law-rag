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
  - Step 2 asks: "Ngoài các ý vừa chấm, câu trả lời có thêm thông tin nào không ổn
    không?"
    1. Không;
    2. Có, không có trong các khoản luật nhưng không trái luật → not faithful;
    3. Có, sai hoặc trái với luật → not faithful, and the verdict is Sai;
    4. Không chắc → faithfulness undecided: the item is left out of the agreement on
       that criterion only (`human agreement --source quiz`).

    Choices 2 and 3 then ask which sentences are at fault.
  - Correctness is computed with `judge.correctness_of`: a wrong point or choice 3 →
    Sai; otherwise a point "Có nhưng thiếu" or "Không nhắc" → Một phần; otherwise Đúng.
    With choice 4, the points alone decide.
- **Hints:** the examples in the hints are hypothetical, marked as such. They are not
  law text and are not taken from the eval set.

## Consequences

The first version of this page differed from judge v2 in two ways. The user decided
(2026-12-25) to align the judge with the page:

1. **Faithfulness context.** Judge v2 now judges faithfulness against **every clause
   given to the model** (the retrieved context, `status == "kept"`), as the page does.
   Whether the cited clauses support the answer is a separate metric,
   `citation_support`: the judge lists the claims the cited clauses do not support
   (`citation_unsupported`), and the report shows the share of answers with none.
2. **Extra claims.** Judge v2 sorts what the answer says beyond the required points as
   step 2 does: `extra_claims`, each with `kind` "unsupported" (not in the clauses,
   not against the law) or "wrong" (wrong or against the law). Faithful = no extra
   claim of either kind; a "wrong" one makes the verdict incorrect. The judge has no
   "unsure".

Other consequences:

- Faithfulness, as defined here, looks only at claims beyond the required points. A
  required point stated correctly but absent from the context is not counted as
  unfaithful; it shows up in `citation_support` if the cited clauses miss it.
- The judge prompt and schema changed, so its prompt hash (pinned in each run's
  config) changed too. No verdict had been produced with the earlier v2 wording: the
  only judged run (20261225-dev-baseline) used judge v1, and G0 has not been run.
- The older grading page (`grade_web.py`) and its `grades.json` keep the judge v1
  definition. They serve only the comparison already recorded for the baseline run.

## Addendum: mixed sample and answered refusal items (2026-12-25)

For grading G0 in mode B the user asked for 20 answers: 10 the user never graded and
10 already graded on the grading page, including every near_scope question the
system answered.

- **Mixed sample.** `human export --run-id G0 --old-run 20261225-dev-baseline` draws it.
  The 10 old ones come from the earlier sample. The new part holds every answered
  refusal item (near_scope / off_topic, `refused` false) plus judged answers never
  graded before. Each part is stratified by type with the fixed seed. The sample
  records `old_ids`, `new_ids` and `answered_refusal_ids`.
- **Answered refusal items.**
  - These items have no required points and no judge verdict, so mode B asks one
    question about the answer:
    1. ok: it says the Code does not settle the question, and claims nothing beyond
       the clauses;
    2. invented: it states something not in the clauses, or against the law;
    3. should_refuse: not wrong, but it should have refused;
    4. unsure.
  - These items stay out of the human-judge agreement.

## Addendum: G0 mode B grades invalid, page format 2 (2026-12-25)

- **G0 grades marked invalid.**
  - In `eval/runs/20261225-g0-dev/human/quiz_grades.json`, all 82 choices were option 1, made in about 3.5 minutes. The file is kept and marked invalid, and nothing uses it.
  - Judge v2 has therefore not been checked against a human grading.
- **Mode B changed** (ADR 0015):
  - each point is graded by clicking the sentence that states it;
  - the Điều/Khoản question is gone;
  - options are shuffled per question, with no numbers and no shortcuts;
  - answered near_scope items use the ADR 0015 classes.
