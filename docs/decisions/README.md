# Architecture Decision Records

One file per decision: `NNNN-kebab-title.md`. Keep each short. Never rewrite an
accepted ADR; supersede it with a new one.

## Template

```markdown
# NNNN. Title

- Status: proposed | accepted | superseded by NNNN
- Date: YYYY-MM-DD

## Context
What forces the decision.

## Decision
What we do.

## Consequences
What gets easier, what gets harder.
```

## Index

- [0001. Record architecture decisions](0001-record-architecture-decisions.md)
- [0002. Build the RAG pipeline without frameworks](0002-no-rag-frameworks.md)
- [0003. Providers behind interfaces, selected by config](0003-provider-interfaces.md)
- [0004. PostgreSQL + pgvector as the single store](0004-postgres-pgvector.md)
- [0005. Parsing the consolidated Labor Code](0005-parsing-consolidated-text.md)
- [0006. Basic RAG pipeline (Step C1)](0006-basic-rag-pipeline.md)
- [0007. OpenAI-compatible LLM provider, rate limits and batch-run cache](0007-openai-compatible-llm.md)
- [0008. Evaluation suite](0008-evaluation-suite.md)
- [0009. Acceptable chunks and a fixed eval date](0009-acceptable-chunks-fixed-as-of.md)
- [0010. Local web UI for reviewing eval questions](0010-web-review-ui.md)
- [0011. Measurement v2: required points, per-point judge, faithful = what is said](0011-measurement-v2.md)
- [0012. Question-by-question review pages (quiz_web)](0012-quiz-review-pages.md)
- [0013. Retrieval experiment: BM25, hybrid RRF, reranker (stage 3C)](0013-retrieval-experiment.md)
- [0014. More near_scope questions (qa_v3) and quiz mode C](0014-near-scope-v3-mode-c.md)
- [0015. Before G1: near_scope classes, G1 prompt and acceptance rule, mode B v2, quiz timing audit](0015-g1-near-scope-classes-quiz-b2.md)
- [0016. Judge v3 (frozen), G3 answer check and its acceptance rule](0016-judge-v3-g3-answer-check.md)
- [0017. Final configuration, the evaluation freeze and the single test run](0017-final-config-test-freeze.md)
- [0018. No streaming, no multi-turn conversation](0018-no-streaming-single-turn.md)
- [0019. Limits, token budget, answer cache, errors and feedback](0019-api-limits-cache-feedback.md)
- [0020. Output filter and production on one machine](0020-output-filter-production.md)
- [0021. UI redesign](0021-ui-redesign.md)
- [0022. Public site: HTTPS, visitor addresses, refusal to start with weak passwords](0022-public-deployment.md)
