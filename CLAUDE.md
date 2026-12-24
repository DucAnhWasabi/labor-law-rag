# CLAUDE.md — labor-law-rag

## Goal

A question-answering assistant for the Vietnamese Labor Code (Bộ luật Lao động).
Every answer must cite the exact Article/Clause (Điều/Khoản) it relies on, and the
assistant must **refuse** when the retrieved sources do not give enough grounds to answer.

Current status: **skeleton only**. No RAG logic (ingestion, retrieval, generation) exists yet.

## Stack

- Backend: Python 3.12, FastAPI, SQLAlchemy 2, Alembic, PostgreSQL 16 + pgvector
- Frontend: React + TypeScript + Vite
- Tooling: Docker Compose, pytest, ruff

## Structure

```
backend/     FastAPI app, DB models, Alembic migrations, provider interfaces, tests
  app/
    api/         HTTP routes (health, later: ask)
    providers/   Embedding / LLM / reranker interfaces + config-driven factory
    law/         .docx parser (Chương > Mục > Điều > Khoản > Điểm), integrity check, chunks
    config.py    Settings, read from environment variables only
    db.py        SQLAlchemy engine/session
  alembic/     Migrations
  tests/
frontend/    React + TS + Vite UI (Vietnamese)
eval/        Evaluation sets and scripts (metrics are produced here)
infra/       Infrastructure files (Postgres init scripts, etc.)
data/        Source legal texts: raw/ (as downloaded), processed/ (chunked)
docs/        Documentation; docs/decisions/ holds ADRs
docker-compose.yml   db + api
```

## Commands

```bash
# Run db + api (from repo root). API on http://localhost:8000
cp .env.example .env          # optional; compose has defaults
docker compose up --build

curl http://localhost:8000/health

# Backend dev (from backend/)
python -m venv .venv && . .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
pytest
ruff check . && ruff format --check .
alembic upgrade head          # needs DATABASE_URL pointing at a running db
uvicorn app.main:app --reload
python -m app.law.report      # parse the law: structure, amendments, integrity, token stats

# Law source (from repo root)
python scripts/download_law.py   # re-download 18/VBHN-VPQH; skips if sha256 matches

# Tests/lint inside the container
docker compose run --rm api pytest
docker compose run --rm api ruff check .

# Frontend (from frontend/)
npm install
npm run dev                   # http://localhost:5173, proxies /api -> :8000
npm run build
```

## Rules

1. **No LangChain, no LlamaIndex** (or similar RAG frameworks). Write the pipeline
   ourselves: chunking, retrieval, reranking, prompting, citation checking.
2. **Embedding, LLM and reranker live behind interfaces** in `backend/app/providers/`.
   Concrete implementations are selected by config (`EMBEDDING_PROVIDER`,
   `LLM_PROVIDER`, `RERANKER_PROVIDER`). Application code depends only on the
   interfaces, never on a vendor SDK directly.
3. **Secrets come from environment variables only.** Keep `.env.example` up to date
   with every variable (no real values). Never commit `.env`. Never hard-code keys.
4. **Do not invent numbers.** Every metric in docs/README (accuracy, recall, latency,
   refusal rate, …) must be produced by a script that was actually run (under `eval/`),
   and the doc must say which script and which dataset produced it.
5. **Language:** code, comments, docstrings, README and docs in **English**.
   LLM prompts and all user-facing UI text in **Vietnamese**.
6. **Record technical decisions** as short ADRs in `docs/decisions/`
   (`NNNN-kebab-title.md`, template in `docs/decisions/README.md`).
7. Answers must carry citations (Điều/Khoản); when evidence is insufficient the system
   refuses rather than guesses. Design every RAG component with this in mind.

## Conventions

- Git: commit when a task asks for it. **Only push when the user explicitly asks**
  ("Chỉ push khi tôi yêu cầu rõ ràng.").

- Keep `pytest` and `ruff check` / `ruff format --check` green before finishing a task.
- New DB schema changes go through an Alembic migration, never `create_all`.
- Tests must not require network access or real API keys; use the `fake` providers.
