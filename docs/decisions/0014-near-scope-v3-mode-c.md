# 0014. More near_scope questions (qa_v3) and quiz mode C

- Status: accepted
- Date: 2026-12-25

## Context

Correct refusal on near_scope questions rests on very few items: 4 in dev and 6 in
test. A near_scope question sounds as if the Labour Code answers it, but the Code does
not settle it: it says nothing, or leaves the point to another document. The user
asked for 20 more, 10 dev and 10 test, on varied topics, not close to nsc-05, nsc-12
or nsc-13. For each, the assistant searched keywords over all 220 Điều and recorded
the nearest clause. The questions go into qa_v3, and qa_v2 stays as it is. A human
check decides which ones enter the eval set.

## Decision

- **qa_v3.jsonl** holds:
  - the 96 items of qa_v2, byte for byte;
  - nsc-15 to nsc-34, drafted by the assistant, all with `verified` = false.

  The notes of each new item carry its keywords (`[kw: a | b]`) and the nearest
  clause(s) (`nearest: d91-k4`).

  qa_v2 stays the default dataset.
- **Keyword table.** `python -m app.evaluation.near_review scan` writes
  `qa_v3.near_scope.md`. For each keyword it lists every matching clause over the
  whole Code: the clause's heading, lead-in or text contains the whole phrase, with
  case and accents ignored. It also quotes the nearest clause verbatim from the parsed
  Code.
- **Drafting rules.**
  - The questions do not copy eval items.
  - A candidate was dropped when the Code turned out to answer it. For example, the
    pension contribution years appear in Điều 219, which amends the Social Insurance
    Law.
  - The same happened to candidates the Code settles by "agreement of the parties"
    (bonuses, allowances), because a correct answer exists.
- **Mode C** (`python -m app.evaluation.quiz_web near`, port 8505) asks of each
  unverified near_scope item: "Bộ luật có trả lời được câu này không?"
  1. No: the item becomes verified and enters the eval set.
  2. Yes: the reviewer picks the clause(s) that answer it; the item stays out.
  3. Partly: clauses are optional; the item stays out.
  4. Unsure: the item stays out.

  Only "No" puts an item in the eval set. The page shows the keyword counts, the
  nearest clauses and a search box over the whole Code. It does not show the drafted
  reference answer before the choice. The answers are logged under `near_review` in
  `qa_v3.review.json`, written through `ReviewStore`. "Back" removes the newest answer.

## Consequences

- Until the review is done, qa_v3 adds nothing to any run, because its new items are
  unverified.
- Splits were set when drafting, 10 dev and 10 test, so the test split gains questions
  that nobody has run.
- Several new questions name a nearby clause that looks like an answer but is not one,
  such as the time limits for discipline when the question asks about damages. These
  test whether the system refuses rather than reuse a nearby number.
