# 0003. Providers behind interfaces, selected by config

- Status: accepted
- Date: 2026-12-24

## Context
Embedding models, LLMs and rerankers will be compared and swapped during development.

## Decision
Define `EmbeddingProvider`, `LLMProvider` and `RerankerProvider` protocols in
`backend/app/providers/base.py`. Implementations are registered by name and chosen via
`EMBEDDING_PROVIDER`, `LLM_PROVIDER`, `RERANKER_PROVIDER`. A `fake` implementation of
each exists for offline tests. API keys come from environment variables only.

## Consequences
Swapping a provider is a config change plus one adapter module. Vendor-specific
features must be exposed through the interface or kept inside the adapter.
