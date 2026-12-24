# labor-law-rag

Question-answering assistant for the Vietnamese Labor Code. Answers cite the
Article/Clause they rely on and the system refuses when the sources are insufficient.

> Status: basic RAG pipeline (dense retrieval + Claude). No evaluation metrics yet.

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

Real answers need `EMBEDDING_PROVIDER=bge-m3`, `LLM_PROVIDER=anthropic`,
`LLM_MODEL=claude-sonnet-5-6` and `ANTHROPIC_API_KEY` in `.env`.

See [CLAUDE.md](CLAUDE.md) for structure, commands and project rules, and
[docs/decisions/](docs/decisions/) for architecture decision records.
