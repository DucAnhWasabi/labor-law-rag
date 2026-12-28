# CLAUDE.md — labor-law-rag

## Goal

A question-answering assistant for the Vietnamese Labor Code (Bộ luật Lao động).
Every answer must cite the exact Article/Clause (Điều/Khoản) it relies on, and the
assistant must **refuse** when the retrieved sources do not give enough grounds to answer.

Current status: **basic RAG (C1)**: parser, ingestion into pgvector, dense retrieval,
point-in-time rules, `/ask` with structured LLM output and citation checking (ADR 0006).
/ask still uses dense retrieval only; BM25, hybrid RRF and a reranker exist for the
retrieval experiment (ADR 0013, `eval/runs/20261225-retrieval-dev/`). No similarity threshold yet.
Evaluation suite (ADR 0008): `eval/datasets/qa_v1.jsonl`, 96 questions verified by the user
(4 dropped). Dev baseline run: `eval/runs/20261225-dev-baseline/` (metrics in its
`report.md`, failure analysis in `failures.md`, human vs judge in `human/agreement.md`).
Measurement v2 (ADR 0011): `eval/datasets/qa_v2.jsonl` (default dataset) adds required /
optional points, drafted by the assistant and later reviewed by the user, except in 4 items
(`docs/evaluation.md`, section 2); judge v2 grades each required point.
Judge v3 (ADR 0016) is frozen to the end of the project. Generation experiments are done:
G1 and G3 were not accepted, so /ask keeps the G0 prompt (`docs/experiments.md`). Final configuration R0 + G0 + judge v3,
frozen at git tag `eval-freeze-v1` (ADR 0017); the test split was run once
(`eval/runs/20261227-test-final/`), results and limitations in `docs/evaluation.md`.
Stage 4 (product): API limits, budget, cache, /articles, /meta, /feedback (ADR 0018, 0019).
Retrieval, answer prompt, model and frozen settings must not change; prove it with
`app.evaluation.parity`. Never run the test split again.
Stage 5 (production on one machine, ADR 0020): output filter, `compose.prod.yml`, nginx, Prometheus,
Grafana, CI, backup/restore, load test; operations in `docs/runbook.md`.
UI redesign (ADR 0021): all colours, sizes and spaces in `frontend/src/tokens.css`, no literal
colour elsewhere.
Public site (ADR 0022): `compose.public.yml` on top of `compose.prod.yml` (Caddy, HTTPS, preflight),
steps in `docs/deploy-public.md`; the local product does not use it. No cloud resource exists yet.
License: MIT for the code only. `private/` holds the user's personal notes: not in git, never link
to it from a file in the repository.

## Stack

- Backend: Python 3.12, FastAPI, SQLAlchemy 2, Alembic, PostgreSQL 16 + pgvector
- Frontend: React + TypeScript + Vite
- Tooling: Docker Compose, pytest, ruff

## Structure

```
backend/     FastAPI app, DB models, Alembic migrations, provider interfaces, tests
  app/
    api/         HTTP routes (/health, /ready, /ask, /articles, /meta, /feedback), errors, limits, runtime
    providers/   Embedding / LLM / reranker interfaces + config-driven factory
    law/         .docx parser (Chương > Mục > Điều > Khoản > Điểm), integrity check, chunks
    rag/         ingestion, retrieval, as_of rules, context, prompt, /ask pipeline
    evaluation/  eval dataset, split, review core + CLI + web UI, metrics, LLM judge, runner, quiz pages (ADR 0008, 0010-0012)
    config.py    Settings, read from environment variables only
    db.py        SQLAlchemy engine/session
  alembic/     Migrations
  tests/
frontend/    React + TS + Vite UI (Vietnamese)
eval/        Eval datasets, runs (eval/runs/), notes; code in backend/app/evaluation
infra/       nginx, prometheus, grafana (provisioned), loadtest, ci override, tests/check_stack.py, postgres init (dev)
.github/     CI: lint, tests, frozen top-8, secret/dependency/image scans, stack test (no LLM key)
data/        Source legal texts: raw/ (as downloaded), processed/ (chunked)
docs/        Documentation; docs/decisions/ holds ADRs
docker-compose.yml   development: db + api
compose.prod.yml     production: db, init, api, nginx, prometheus, node-exporter, grafana
compose.public.yml   on top of it: public site with HTTPS (edge = Caddy, preflight)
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
# bge-m3 locally: pip install torch --index-url https://download.pytorch.org/whl/cpu
#                 pip install -e ".[dev,embeddings]"
pytest
ruff check . && ruff format --check .
alembic upgrade head          # needs DATABASE_URL pointing at a running db
uvicorn app.main:app --reload
python -m app.law.report      # parse the law: structure, amendments, integrity, token stats
python -m app.rag.ingest      # idempotent: embed changed chunks into pgvector
python -m app.rag.smoke       # run the 6 smoke questions with the configured providers
python -m app.evaluation.review_web      # web UI to verify eval questions, 127.0.0.1:8501 (dev extra)
python -m app.evaluation.review          # same in the terminal (eval/datasets/qa_v2.jsonl)
python -m app.evaluation.quiz_web points [--dataset P] [--reopened]   # question-by-question review of points (127.0.0.1:8503)
python -m app.evaluation.quiz_web answers --run-id ID   # blind question-by-question grading (8504)
python -m app.evaluation.quiz_web near   # mode C: can the Code answer each drafted near_scope question (qa_v3, 8505)
python -m app.evaluation.run --split dev # eval run -> eval/runs/<run_id>/ (resumable)
python -m app.evaluation.retrieval_eval --split dev   # R0-R3 retrieval comparison, no LLM (ADR 0013)
python -m app.evaluation.retrieval_r4 --split dev     # R4: fewer candidates reranked, fp32 and int8 (ADR 0013)
python -m app.evaluation.near_judge --run-id ID       # near_scope classes refused / not_specified / unsafe (ADR 0015)
python -m app.evaluation.compare_gen --base G0 --candidate G1   # G1 acceptance rule, fixed before the run (ADR 0015)
python -m app.evaluation.compare_gen --base G0 --candidate G3 --rule g3 --draft G1   # G3 rule (ADR 0016)
python -m app.evaluation.rejudge --run-id ID --old-dataset PATH   # re-grade answers whose points changed after a run
python -m app.evaluation.rejudge --run-id ID --judge-upgrade      # move a run to judge v3: re-grade answers not fully correct (ADR 0016)
python -m app.evaluation.agreement_v2 --run-id ID                 # user (mode B) vs judge v2: per point, per answer, near_scope
python -m app.evaluation.quiz_audit [--run-id ID] [--apply] [--reopen]   # timing audit of quiz modes A/B/C (ADR 0015)
python -m app.evaluation.human invalidate --run-id ID --reason "..."   # mark unusable mode B grades
python -m app.evaluation.human export-by-type --run-id ID     # test-run sample: 12 by type + answered near_scope
python -m app.evaluation.human correct --run-id ID --item ID --step refusal --value yes --reason "..."
python -m app.evaluation.parity       # dev questions through POST /ask vs the frozen run; needs bge-m3 + db, no LLM
python -m app.evaluation.injection    # 8 injection questions, real model, API on :8000 -> eval/injection/
python -m app.evaluation.freeze write | check --run-id ID     # eval freeze before the test run (ADR 0017)

python -m app.evaluation.vectors build|load|check   # stored bge-m3 vectors; check = top-8 vs the frozen run, no model

# Production (from repo root; .env needs POSTGRES_PASSWORD, GRAFANA_ADMIN_PASSWORD, LLM_API_KEY)
docker compose -f compose.prod.yml up -d --build --wait   # http://localhost:8088, /grafana/
python infra/tests/check_stack.py [--ask]   # outside checks: headers, hidden paths, forged IP, monitoring
python infra/tests/check_public.py DOMAIN     # public site from outside, no LLM call
python infra/tests/vm/run.py [STEP]          # whole public deployment on an empty Ubuntu VM (needs KVM; ~1 h; 6 real questions)
scripts/setup_server.sh ; scripts/update_server.sh [REF | --rollback]   # on the public server only
python infra/tests/scan_images.py            # known vulnerabilities -> docs/image-scan.md
python scripts/answer_variability.py         # saved answers to the same question -> eval/variability/
scripts/backup.sh ; scripts/restore.sh FILE [--replace]
python infra/loadtest/run.py                # simulated LLM, ~12 min; stop the production stack first

# Law source (from repo root)
python scripts/download_law.py   # re-download 18/VBHN-VPQH; skips if sha256 matches

# Tests/lint inside the container
docker compose run --rm api pytest
docker compose run --rm api ruff check .
docker compose run --rm api python -m app.rag.ingest   # after `up`; EMBEDDING_PROVIDER from .env

# Frontend (from frontend/)
npm install
npm run dev                   # http://localhost:5173, proxies /api -> :8000
npm run build
npm run lint                  # ESLint: hooks, accessibility, no raw HTML
npm run e2e                   # Playwright on the installed Chrome: units, sample screens at 5 widths, flows (scripts/e2e_server.py); SHOTS=../docs/screenshots saves pictures
LIVE=1 npm run e2e            # 3 questions, real model, API on :8000 (or API_TARGET=http://127.0.0.1:8088/api); timings and pictures in docs/screenshots
# Sample screens, no server needed: http://localhost:5173/?mau=tra-loi (states: src/sample/sampleApi.ts)
backend/.venv/Scripts/python scripts/make_ui_samples.py   # from repo root: sample data from the parsed Code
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
