# Notes on the human grading of run 20261225-dev-baseline

- `grades.json`: the blind grades used for `agreement.md` (20 answers, graded by the user
  2026-12-25 02:47-03:15).
- `grades.v1.json`: a first pass, set aside at the user's request and not used. All 20
  answers had the same grade (correct / faithful / references yes), most saved 2-4 s
  apart, including answers that are wrong on checkable facts (mul-02).
- Correctness is the criterion the agreement speaks to: 18/20, Cohen's kappa 0.80.
- Faithful and references_match: the human gave one value to all 20 answers, so kappa is
  0 by construction and only percent agreement is informative. For references_match, 6 of
  the 7 disagreements are answers whose text names no Điều/Khoản (`text_refs` empty in
  `results.jsonl`), where the definition gives "none"; the human graded "yes", most likely
  judging the structured citation list shown beside the answer. The grading page labels
  this criterion "Số Điều/Khoản trong lời văn khớp nội dung?" and shows the citations next
  to it, so the criterion was easy to read that way.

## Why the first grading (v1) was replaced, and what the user had seen

Times are 2026-12-25, UTC+7, taken from the `saved_at` fields of the grade files and
from the session log.

- 02:17-02:22: first pass, now `grades.v1.json`.
- 02:22: the user reported it done. The assistant computed agreement once, did not
  commit it, and reported why the pass could not measure the judge:
  - all 20 answers had the same grade (correct / faithful / references yes), most
    saved 2-4 s apart;
  - at least 4 grades contradict checkable facts: mul-02 says the Code has a single
    disciplinary form while clauses 1-4 of Điều 124 list four, and the answer text of
    dir-12, dir-20 and dir-29 writes no Điều/Khoản number, which makes criterion 3
    "none";
  - one grader giving the same value to every answer makes kappa 0 whatever the judge
    does.

  The assistant checked the page in a real browser: radios start empty after a save,
  so the uniform grades were not a UI bug.
- 02:45: at the user's request ("Cất bản cũ, tôi sẽ chấm lại 20 câu"), the pass was
  moved to `grades.v1.json`. The agreement files computed from it were deleted. None of
  it had been committed.
- 02:47-03:15: regrade, `grades.json`, used for `agreement.md`.

What the user could have seen of the judge before regrading:

- **Shown in the assistant's message:**
  - the four facts above (mul-02, dir-12, dir-20, dir-29), which come from the law
    text and the answer text, not from the judge;
  - the remark that 9 answers in the sample were failures. That count is derived from
    the judge.
- **Present but not opened:** the output of the agreement command, with the judge's
  grades and explanations for each disagreement, sat in a collapsed tool-output cell.
  `results.jsonl` and `failures.md` in the repo also hold the judge's grades. Asked on
  2026-12-25, the user answered that they had looked at none of these ("Chưa xem gì").

The regrade was therefore blind to individual judge grades but not to that count. Before
regrading, the assistant also restated the definition of criterion 3: choose "none" when
the answer text writes no number, even if the answer is right. In 6 of the 7
references_match disagreements that remain, the human still chose "yes" where the answer
text has no number. The label has been changed since ("Số Điều/Khoản viết trong câu trả
lời", option "Không nhắc", ADR 0011).
