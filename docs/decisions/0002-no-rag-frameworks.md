# 0002. Build the RAG pipeline without frameworks

- Status: accepted
- Date: 2026-12-24

## Context
The assistant must cite exact Articles/Clauses and refuse when evidence is weak.
That requires full control over chunking by legal structure, retrieval, prompting
and citation verification. Frameworks such as LangChain and LlamaIndex add
abstraction layers that hide these steps and change frequently.

## Decision
Do not use LangChain, LlamaIndex or similar RAG frameworks. Implement the pipeline
directly on top of SQLAlchemy/pgvector and thin provider interfaces.

## Consequences
More code to write and test ourselves; every step is explicit, debuggable and
measurable by the eval scripts.
