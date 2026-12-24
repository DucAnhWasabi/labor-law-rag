# labor-law-rag

Question-answering assistant for the Vietnamese Labor Code. Answers cite the
Article/Clause they rely on and the system refuses when the sources are insufficient.

> Status: project skeleton. RAG logic is not implemented yet.

## Quick start

```bash
cp .env.example .env      # optional
docker compose up --build
curl http://localhost:8000/health   # {"status":"ok"}
```

See [CLAUDE.md](CLAUDE.md) for structure, commands and project rules, and
[docs/decisions/](docs/decisions/) for architecture decision records.
