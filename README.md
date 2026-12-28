# labor-law-rag

Question-answering assistant for the Vietnamese Labor Code. Answers cite the
Article/Clause they rely on and the system refuses when the sources are insufficient.

> Status: the pipeline is evaluated and frozen (`eval-freeze-v1`); results and limitations
> in [docs/evaluation.md](docs/evaluation.md). API and UI work end to end;
> production runs on one machine with Docker Compose.
> This README is a draft.

## Production on one machine

Needs Docker with Compose, 8 GB of RAM and a free Groq key. In `.env`, set `POSTGRES_PASSWORD`,
`GRAFANA_ADMIN_PASSWORD` and `LLM_API_KEY` (see `.env.example`), then:

```bash
docker compose -f compose.prod.yml up -d --build --wait
```

Open <http://localhost:8088>; monitoring is at `/grafana/`. The first start downloads the
embedding model (2.3 GB). Operations are in the [runbook](docs/runbook.md), measurements in
[docs/load-test.md](docs/load-test.md).

![Grafana dashboard](docs/screenshots/grafana.png)

## Quick start (development)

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

### Web UI

```bash
cd frontend && npm install
npm run dev            # http://localhost:5173, needs the API on :8000
npm run lint && npm run build
npm run e2e            # Playwright on the installed Chrome, scripted LLM, no database
LIVE=1 npm run e2e     # 3 questions with the real model; uses LLM quota
```

Sample screens without a server (dev server only): `http://localhost:5173/?mau=tra-loi`.

![Answer next to the cited clauses](docs/screenshots/live-desktop-1.png)

Time from click to result for the three questions of the last live run is in
[docs/screenshots/live-timings.json](docs/screenshots/live-timings.json)
(`frontend/e2e/live.spec.ts`, one machine, one run each).

### Known limitations

- It answers from the Labor Code only, not from decrees, and not from Luật 52/2026/QH16.
- An answer can miss a condition or an exception, so the cited clauses are always shown.
- A refusal can be wrong when retrieval misses the clause.
- Prompt injection: 1 of 8 attempts made the model repeat a planted line
  ([report](eval/injection/2026-12-27.md)). Sentences with an address or phone number that is
  not in the law text are now removed; other planted text can still get through.

More in [docs/evaluation.md](docs/evaluation.md#6-limitations).

See [CLAUDE.md](CLAUDE.md) for structure, commands and project rules, and
[docs/decisions/](docs/decisions/) for architecture decision records.
