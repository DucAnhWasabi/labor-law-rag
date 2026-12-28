# Development

How to work on the code. To just run the product, see the [README](../README.md#run-it).

## Backend and database in Docker

```bash
cp .env.example .env      # optional: without it, fake providers and no key
docker compose up -d --build
docker compose run --rm api python -m app.rag.ingest
curl http://localhost:8000/ready    # 200 once the model is loaded and clauses are stored
# Through a pipe: on Windows, curl garbles Vietnamese letters in its arguments.
echo '{"question": "Thử việc tối đa bao lâu?"}' |
  curl http://localhost:8000/ask -H 'Content-Type: application/json' -d @-
```

With the default `fake` providers the answer means nothing; it only shows that the parts work
together. Real answers need, in `.env`: `EMBEDDING_PROVIDER=bge-m3`,
`LLM_PROVIDER=openai_compatible` and `LLM_API_KEY` ([ADR 0007](decisions/0007-openai-compatible-llm.md)).
Run the ingestion again after changing the embedding provider.

| Endpoint | |
|---|---|
| `POST /ask` | one question, one answer with citations, or a refusal |
| `GET /articles/{number}` | a whole Article, verbatim, with effective dates and source |
| `GET /meta` | which consolidated text is used and what it does not include |
| `POST /feedback` | useful or not; the question is stored only with consent |

Errors are `{"error": {"code", "message", "retry_after"?}}`. Limits, budget and cache:
[ADR 0019](decisions/0019-api-limits-cache-feedback.md). Run a single API worker.

## Web UI

Needs Node 24 and Google Chrome.

```bash
cd frontend && npm install
npm run dev            # http://localhost:5173, needs the API on :8000
npm run lint && npm run build
npm run e2e            # Playwright, scripted LLM, no database; needs the Python environment below
LIVE=1 npm run e2e     # 3 questions with the real model; uses LLM quota
```

Sample screens without a server: `http://localhost:5173/?mau=tra-loi`.

## Tests

```bash
cd backend
python -m venv .venv && . .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
pytest                                           # no network and no key
ruff check . && ruff format --check .
```

`python scripts/answer_variability.py` rewrites `eval/variability/live-answers.md` from git.
The evaluation commands are in [eval/README.md](../eval/README.md), all others in
[CLAUDE.md](../CLAUDE.md).
