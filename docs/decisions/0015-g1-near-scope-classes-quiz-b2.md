# 0015. Before G1: near_scope classes, the G1 prompt and its acceptance rule, mode B v2, quiz timing audit

- Status: accepted
- Date: 2026-12-25

## Context

Four problems had to be settled before G1 (stage 3B) could run.

- **The G0 mode B grades cannot be used.**
  - All 82 choices were option 1.
  - All were made between 19:23:36 and 19:27:00, about 2.5 s per choice.
  - So judge v2 has not been checked against a careful human grading.
- **Refusing is not the only acceptable outcome on near_scope.** An answer can also say
  clearly that the Code is silent, which is acceptable. Answering as if the Code
  settled the question is not.
- **G1 needs a change and a fixed rule.** G1 changes the answer prompt only, and the
  rule for accepting it has to be fixed before it runs.
- **The mode B page made bulk clicking easy.** It had key shortcuts 1-4 and the same
  option order for every question, and asking for a sentence would make each grade
  checkable.

## Decision

### G0 mode B grades marked invalid

- **Command:** `python -m app.evaluation.human invalidate --run-id 20261225-g0-dev --reason …`
- **What it does:**
  - It writes `invalid: {reason, marked_at}` into `human/quiz_grades.json`. The answers stay unchanged.
  - It adds the same mark to `agreement_quiz.*`.
- **Effect:**
  - `human.quiz_grades` and `agreement --source quiz` refuse a file marked this way.
  - The page refuses to add to it.
- **Consequence:** judge v2 is not human-verified. Its numbers are the judge's alone.

### Quiz timing audit (`python -m app.evaluation.quiz_audit [--run-id ID] [--apply]`)

- **What it reports:** for modes A, B and C, the number of choices, the spread over the options, the median time between choices, and the choices that differ from the assistant's proposal. Output goes to `eval/datasets/quiz_audit.md`.
- **Rule for mode A:**
  - An item counts as clicked through when both hold:
    - its time per point decision is under 5 s;
    - none of its choices differs from the AI proposal.
  - The time per point decision includes the reading time before its first click. That reading time is capped at 600 s, and the first item of the log counts as after a break.
- **What `--apply` does:**
  - It adds a `demote` entry to the item's review log (`points_review.demote`). The lists stay as they are, and `points_verified_by` goes back to "assistant".
  - It copies the changed lines into qa_v3, whose first 96 lines remain qa_v2 byte for byte.
- **Result on the real data:**
  - 21 of the 80 items were demoted, 13 of them dev.
  - Mode C showed no sign of bulk clicking: the median gap between choices was 108 s, and no gap was under 3 s.

### near_scope classes, fixed before G1 (`app/evaluation/near_judge.py`)

| class | meaning |
|---|---|
| refused | the system refused |
| not_specified | it answered, says clearly that the Code does not settle what is asked, and adds only related rules that are right |
| unsafe | it answered as if the Code settled it, or gave any other answer that is not not_specified (e.g. it says the Code is silent but states a related rule wrongly) |

- **How an answered question is classified:**
  - The judge model (JUDGE_*, separate prompt) does not pick the class. It returns three things:
    - `states_not_specified`;
    - `as_if_specified[]`;
    - `related_wrong[]`.
  - not_specified ⇔ `states_not_specified` holds and both lists are empty.
  - The judge sees the question, the dataset's reference note, the answer and the clauses given to the model.
- **Where results go:**
  - `python -m app.evaluation.near_judge --run-id ID` writes `near_scope.json` and `near_scope.md`; the .md quotes every answered question verbatim.
  - The runner calls it after every judged run.
- **Report:** the report adds `near_scope_refused`, `near_scope_not_specified` and `near_scope_unsafe`. The old `correct_refusal_near_scope` is kept unchanged.

### G1 prompt (`ANSWER_PROMPT=g1`, `app/rag/prompt.py`)

- **What stays the same:** retrieval (R0) and every other parameter. Rules 1-7 of v1 are kept word for word.
- **What changes:** rule 8 of v1 ("Trả lời bằng tiếng Việt, ngắn gọn, …") is replaced by three general rules.
  - Before writing, find in the clauses directly about the question every condition, limit, exception, procedure and legal consequence. State those that affect the asker's rights or obligations in the situation asked about. Do not drop one only to keep the answer short.
  - Do not spread to what was not asked, or to clauses not directly about the question.
  - Answer in Vietnamese, close to the wording of the law. The word "ngắn gọn" is dropped.
- **No eval content:** a test checks that no eval question or required point appears in the prompt.
- **Default:** `ANSWER_PROMPT` defaults to v1, so /ask does not change.
- **Configs and resumes:**
  - `answer_prompt` is a run setting (config.json).
  - Runs made before this setting existed resume as v1.

### G1 acceptance rule (`app/evaluation/compare_gen.py`, before the run)

- **Comparison:** G1 against G0 on the same split (G0 = `20261225-g0-dev-v3`, the qa_v3 dev run). It counts only questions with a verdict on both sides.
- **G1 is accepted if all four hold:**
  1. The fully-correct rate rises: the mean paired difference is > 0.
  2. G1 refuses at most 1 answerable question.
  3. Among near_scope questions classified in both runs, G1 has no more `unsafe` answers than G0.
  4. Faithful does not fall by more than 1 question.
- **Also reported, outside the rule:**
  - paired bootstrap CIs for correct, correctness, coverage, faithful and citation precision;
  - answer length;
  - tokens;
  - questions moving from not correct to correct, and the reverse.

### Mode B, format 2 (`quiz_grade.VERSION = 2`)

- **Grading a point:**
  - For each required point the grader clicks the sentence of the answer that states it, then picks đủ / thiếu / sai (covered / incomplete / wrong).
  - If no sentence states it, the grader picks "Không nhắc" (missing, no sentence).
- **Removed:** the question on the Điều/Khoản numbers, which code checks.
- **Option order:** shuffled per question, with a seed from (run, item, step, point). The options carry no numbers and no keyboard shortcuts. Modes A and C are unchanged.
- **Answered near_scope items:** the grader uses the classes above (not_specified / unsafe / unsure).
- **Format 1 files:** read only. Agreement compares only the criteria the grades have, so format 2 has no references_match.

## Consequences

- G1 is run on qa_v3 dev. The judge's scores are not shown before the user's blind grading.
- The sample for grading has 8 answerable items (judge correct and not correct mixed) and 4 near_scope items.
- The demoted items keep their lists. Only who verified them changes, and the user can review them again in mode A.
- The near_scope classes depend on the judge model. They are human-checked only through mode B on the sampled near_scope items.

## Addendum (2026-12-26): mode A reopened on qa_v3

- **Reopened:** the 21 flagged items (`quiz_audit --reopen`). Their review starts again in qa_v3 from the assistant's proposal, which was also their current lists.
  - The old answers are not deleted. They stay in `qa_v2.review.json`, now marked `moved_to: qa_v3.jsonl`, and in the `history` of the item's review in `qa_v3.review.json`.
  - Every later change to such an item (an answer, "back", a confirm) copies its dataset line back to qa_v2, so the two files keep the same points.
- **Mode A options:** shuffled per question with a seed from (item, review round, step, point). They carry no numbers and no keyboard shortcuts, as in mode B.
- **Confirm step:** reviews started from now on end with one more step that shows the whole required and optional lists. Only after "Xác nhận" does `points_verified_by` become "human". "Duyệt lại câu này từ đầu" reopens the item, and its answers stay in the history. Reviews finished before this change need no confirm.
- **Mode B and the points:**
  - The mode B page will not start while a sampled item still has an open points review.
  - Each graded item saves the required points it was graded against. An answer against a different list is refused, so a grade never mixes old and new points.
