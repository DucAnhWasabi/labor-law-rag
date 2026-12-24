# 0004. PostgreSQL + pgvector as the single store

- Status: accepted
- Date: 2026-12-24

## Context
We need to store legal text with its structure (Chương/Điều/Khoản), embeddings and
metadata, and query them together.

## Decision
Use PostgreSQL 16 with the pgvector extension (`pgvector/pgvector:pg16` image), accessed
through SQLAlchemy 2 with schema managed by Alembic.

## Consequences
One database for relational data, full-text search and vectors; no separate vector
service to operate. Vector index tuning is done in Postgres.
