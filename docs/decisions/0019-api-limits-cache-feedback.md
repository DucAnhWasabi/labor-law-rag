# 0019. Limits, token budget, answer cache, errors and feedback

- Status: accepted
- Date: 2026-12-28

## Context

/ask calls a free Groq plan (200K tokens and 100 requests per day, ADR 0007) and runs an
embedding model on the CPU. It needs protection from overload, and the frozen
configuration (ADR 0017) must not change.

## Decision

Defaults are in `backend/app/config.py`; every value is an environment variable.

- **Frozen parts stay untouched.** The guards wrap the providers and pass arguments on
  unchanged. `python -m app.evaluation.parity` replays the dev questions through
  `POST /ask` without an LLM and compares the top-8 and the bytes of each LLM request with
  the frozen dev run. Report: `eval/freeze/parity-20261225-g0-dev-v3.md`.
- **Threads.** /ask is async; embedding, search and the LLM call run in 4 worker threads,
  embeddings one at a time. No free worker in 5 s: `SERVER_BUSY`. Over 45 s: `TIMEOUT`.
  A thread cannot be killed, so it finishes in the background, starts no new LLM call, and
  its answer still goes to the cache.
- **Rate limit per IP** (sliding window): 5 questions a minute and 40 a day.
  `X-Forwarded-For` is ignored unless `TRUSTED_PROXY_COUNT` is set, since clients can forge it.
- **Budget for all users:** 150K tokens and 80 requests over the last 24 hours, in
  PostgreSQL. It is a rolling day because Groq counts one. An estimate is reserved before
  the call and corrected with the real usage. When it is used up, /ask answers
  `DAILY_BUDGET_EXHAUSTED` with `retry_after`; reading Articles still works.
- **Answer cache:** key = normalised question + `as_of` + `config_version` (a hash of model,
  parameters, prompt, schema, retrieval settings and law text). 24 h TTL, 500 entries, in
  memory. The response says `from_cache` and `cached_at`. No question text is kept.
- **Errors:** always `{"error": {"code", "message", "retry_after"?}}`, with a Vietnamese
  message. An LLM failure is an error, never a refusal. Logs hold no question text.
- **Question length:** 500 characters.
- **Prompt injection:** a question cannot open or close the tags of our prompt; their `<` is
  replaced. No dev question is affected. Citations outside the context are still rejected.
- **Feedback:** useful or not, a fixed reason, an optional note. The question and the answer
  are stored only when the user agrees in that same form. The API drops them otherwise and
  a database constraint enforces it. The note is stored as typed.

## Consequences

- The rate limiter and the cache live in one process: run a single uvicorn worker, or move
  them to a shared store first. The budget is already shared.
- A restart empties the cache and the rate limits, not the budget.
- The unit tests for injection use a stub LLM. With the real model, 1 of 8 attempts worked:
  the answer repeated a line planted in the question (`eval/injection/2026-12-27.md`,
  limitation in `docs/evaluation.md`). The prompt is frozen; ADR 0020 adds
  a filter on the output.
