# CV bullets

Pick one version. Every number has its source below. The project was built with the help of an AI
coding assistant: say so when asked, and only claim what you can explain without it
([questions to practise](interview-prep.md)).

## AI Engineer

- Built a question-answering system for the Vietnamese Labor Code without a RAG framework: clause-level chunks, bge-m3 embeddings, pgvector search and citations checked against the retrieved text.
- Froze the configuration and ran a held-out test once: needed clauses retrieved with Recall@8 of 0.99 (n = 40), 67.5% of answers fully correct (95% CI 52.5–82.5%), and 11 of 13 questions that the Code does not settle refused.
- Compared hybrid search, reranking, a new prompt and an LLM self-check on the same questions with bootstrap intervals, and rejected all four for latency, safety or lack of a clear gain.

## Backend Engineer

- Built a FastAPI service around a slow, rate-limited LLM API: bounded worker pool, request deadlines, answer cache, per-client rate limits and a token budget reserved atomically in PostgreSQL.
- Load-tested the full stack with a simulated LLM: 174 answers a minute at 8 concurrent users with a p95 of 3.4 s, and traced the limit to the worker pool and serial embedding.
- Wrote a parser that turns the 220-Article Code into 676 dated clauses and fails if the result differs from the source text; queries respect the date on which a clause took effect.

## DevOps / Cloud Engineer

- Packaged a 7-service production stack with Docker Compose: nginx as the only published port, read-only containers without root, images pinned by digest, and internal networks for data and metrics.
- Set up a 5-job GitHub Actions pipeline with no secrets: tests, secret and vulnerability scans, a start of the whole stack, and a backup restored and checked against 56 reference searches.
- Added Prometheus metrics, a Grafana dashboard and 9 alert rules as code, and a runbook covering updates, rollback, restore and sizing (about 2.5 GiB in use, 8 GiB recommended).

## Sources

| Number | File |
|---|---|
| Recall@8 0.988, fully correct 0.675 [0.525, 0.825], n = 40; refused 0.846 of 13 = 11 | [test report](../eval/runs/20261227-test-final/report.md) |
| Four rejected ideas and the reasons | [experiments.md](experiments.md), [evaluation.md, section 4](evaluation.md#4-experiments-that-were-not-accepted) |
| 174 answers a minute, p95 3.42 s, 8 users, simulated LLM | [eval/load/2026-12-28.md](../eval/load/2026-12-28.md) |
| 220 Articles; 676 clauses, of which 674 searchable | [parser.py](../backend/app/law/parser.py#L18), [ADR 0006](decisions/0006-basic-rag-pipeline.md) |
| 7 services | [compose.prod.yml](../compose.prod.yml) |
| 5 jobs; 56 reference searches | [ci.yml](../.github/workflows/ci.yml), [restore.sh](../scripts/restore.sh) |
| 9 alert rules | [rules.yml](../infra/grafana/provisioning/alerting/rules.yml) |
| About 2,560 MiB, 8 GiB | [runbook.md](runbook.md#moving-to-ec2) |
