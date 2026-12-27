# 0018. No streaming, no multi-turn conversation

- Status: accepted
- Date: 2026-12-28

## Context

Stage 4 turns the frozen pipeline (ADR 0017) into a product. Chat products usually
stream the answer and keep a conversation. Both would change what was evaluated.

## Decision

`POST /ask` takes one question and returns one complete JSON answer.

**No streaming**, because:

- The answer is checked only once it is complete. Citations are matched against the
  context, and an answer without a valid citation becomes a refusal. A streamed answer
  could be on screen before the system decides to refuse it.
- The model returns one JSON object (answer, citations, refused). `refused` comes last.
- The user must compare the answer with the law text. Both appear together.

**No multi-turn**, because:

- The evaluation covers single questions only. There are no numbers for follow-ups.
- A follow-up ("thế còn 12 tháng thì sao?") needs a rewrite step before retrieval. That is
  a new prompt and a change to retrieval, both frozen.
- History makes every request larger, and the free Groq quota is small (ADR 0007).
- History would mean storing questions, which are not stored by default (ADR 0019).

## Consequences

- The user waits for the whole answer, so the UI needs a clear loading state.
- The UI says that every question is answered on its own.
- Either feature needs its own evaluation before it can be added.
