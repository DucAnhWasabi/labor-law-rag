# labor-law-rag

Question-answering assistant for the Vietnamese Labor Code. Answers cite the
Article/Clause they rely on and the system refuses when the sources are insufficient.

> Status: the pipeline is evaluated and frozen (`eval-freeze-v1`); results and limitations
> in [docs/evaluation.md](docs/evaluation.md). The product API is done, the UI is in progress.

## Quick start

```bash
cp .env.example .env      # optional
docker compose up --build
curl http://localhost:8000/health   # {"status":"ok"}
docker compose run --rm api python -m app.rag.ingest
curl http://localhost:8000/ready    # 200 once the model is loaded and chunks exist
curl -X POST http://localhost:8000/ask -H 'Content-Type: application/json' \
  -d '{"question": "Thử việc tối đa bao lâu?", "as_of": "2026-12-24"}'
```

Real answers need `EMBEDDING_PROVIDER=bge-m3` and an LLM in `.env`, e.g. Groq:
`LLM_PROVIDER=openai_compatible`, `LLM_BASE_URL=https://api.groq.com/openai/v1`,
`LLM_MODEL=openai/gpt-oss-120b`, `LLM_API_KEY` (see `.env.example`, ADR 0007).

| Endpoint | |
|---|---|
| `POST /ask` | one question, one answer with citations, or a refusal |
| `GET /articles/{number}` | a whole Article, verbatim, with effective dates and source |
| `GET /meta` | which consolidated text is used and what it does not include |
| `POST /feedback` | useful or not; the question is stored only with consent |

Errors are `{"error": {"code", "message", "retry_after"?}}`. Limits, budget and cache:
[ADR 0019](docs/decisions/0019-api-limits-cache-feedback.md). Run a single API worker.

See [CLAUDE.md](CLAUDE.md) for structure, commands and project rules, and
[docs/decisions/](docs/decisions/) for architecture decision records.
