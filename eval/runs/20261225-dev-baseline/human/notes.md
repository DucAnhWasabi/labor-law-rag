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
