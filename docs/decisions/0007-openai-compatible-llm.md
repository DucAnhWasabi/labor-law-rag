# 0007. OpenAI-compatible LLM provider, rate limits and batch-run cache

- Status: accepted
- Date: 2026-12-24

## Context
The project does not use the paid Claude API. Generation must run on Groq
(`openai/gpt-oss-120b`, free tier) or a local Ollama, both of which expose an
OpenAI-compatible Chat Completions API. The Groq free tier for this model is
10 requests/min, 100 requests/day, 8K tokens/min, 200K tokens/day (Groq rate-limit
docs, 2026-12-24).

## Decision
- **Provider `openai_compatible`** (`app/providers/openai_compatible.py`), plain HTTP
  with httpx, configured by `LLM_BASE_URL`, `LLM_MODEL`, `LLM_API_KEY` (optional, for
  Ollama). The Anthropic adapter stays but is not the default (`LLM_PROVIDER` defaults
  to `fake`).
- **Structured output**, per the Groq docs for `openai/gpt-oss-120b`:
  `response_format = {type: json_schema, json_schema: {strict: true, schema}}`
  (constrained decoding; all properties required, `additionalProperties: false`, which
  the answer schema meets). `reasoning_effort` comes from `LLM_EFFORT`;
  `max_completion_tokens` from `LLM_MAX_TOKENS`.
- **Validation:** the pipeline validates the answer with Pydantic (`LLMAnswer`). A
  mismatch (invalid JSON, wrong fields, or the endpoint's own schema 400) is retried
  once; a second mismatch is an `LLMSchemaError` → HTTP 502 with a clear message.
- **429:** wait `retry-after` (exponential backoff if absent), at most
  `LLM_MAX_RETRIES` times and never more than `LLM_MAX_RETRY_WAIT_SECONDS` per wait,
  then `LLMRateLimitError` → 503. A daily quota (message names tokens/requests per day,
  or the RPD remaining header is 0) is `LLMQuotaExceededError` → 429, not retried.
  Neither is a refusal: the response carries no `refused` field. Organization ids are
  stripped from provider error messages.
- **Safety refusals** (`message.refusal`) map to `refusal_reason: llm_refusal`.
- **Batch runs only** (smoke now, eval later, `app/rag/llm_runtime.py`):
  - `PacedLLM` paces calls under `LLM_TOKENS_PER_MINUTE` / `LLM_REQUESTS_PER_MINUTE`
    with a 60 s sliding window of the tokens actually used.
  - `CachingLLM` caches answers on disk (`LLM_CACHE_DIR`, git-ignored `eval/cache/`),
    keyed by provider + generation parameters + system prompt + messages (which carry
    the context) + schema + max tokens. Only schema-valid answers are stored.
  - `/ask` uses neither.
- **Prompt:** rules for the subject of a right or obligation (employee vs employer vs
  others) and for refusing when on-topic context lacks the specific information
  ("Bộ luật không quy định cụ thể"). The prompt holds no example taken from the smoke
  questions; the citation id is described by its pattern only.

## Consequences
- Any OpenAI-compatible server can be used without code changes; features beyond the
  common API (strict schemas, `reasoning_effort`) depend on the endpoint.
- Cached smoke/eval answers make reruns cheap but go stale silently only if the key
  material misses something that changes the output (e.g. a server-side model update
  under the same id).
- On the free tier, a full eval run is bounded by 100 requests/day.
