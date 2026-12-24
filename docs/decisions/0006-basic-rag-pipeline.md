# 0006. Basic RAG pipeline (Step C1)

- Status: accepted
- Date: 2026-12-24

## Context
Step C1 adds the first end-to-end answer path: dense retrieval, point-in-time rules,
generation with citations, and refusal. Hybrid search, a reranker and a similarity
threshold are explicitly out of scope until there is a dev set (stage 3).

## Decision
- **Two texts per chunk.** `content` holds the verbatim clause lines (shown to users and
  in citations). `embed_text` = Điều heading + câu dẫn + content (what is embedded).
  Very short chunks (e.g. d107-k5, d200-k3) are kept unchanged.
- **Embedding:** BGE-M3 dense vectors (normalised [CLS]), CPU, pinned revision, loaded
  with `transformers` (`embeddings` extra; CPU-only torch in the image). The HF cache is
  a Docker volume. Every stored vector carries an `embedding_key`
  (provider/model/revision); retrieval only compares vectors of the current key.
- **Store and search:** table `chunks` (Alembic 0002), pgvector `vector(1024)`, cosine
  distance, exact search (no HNSW/IVF index: 676 rows). Non-searchable chunks
  (Điều 219) are stored without an embedding and never retrieved. Top-k from
  `RETRIEVAL_TOP_K`, default 8. Scores of the top-k are logged and returned.
- **Idempotent ingestion** (`python -m app.rag.ingest`): a chunk is re-embedded only
  when its `embed_text` or the embedding key changes; other changes update the row;
  rows the parser no longer produces are deleted.
- **Point-in-time rules** (`as_of`, default today in Vietnam, UTC+7). Each clause has
  `change_type` = `added` (footnote "Khoản này được bổ sung") or `amended` (any other
  clause/point amendment), and `text_effective_from`. For an `as_of` before that date:
  `added` → the clause is dropped, no refusal; `amended` → refusal
  `version_unavailable` if the clause is in the top 3 by retrieval rank, otherwise it is
  dropped with a warning. Ranks are the original retrieval ranks. `as_of` before
  2021-01-01 → `version_unavailable` without retrieval. `as_of` after `coverage_until`
  → warning naming the laws listed in `metadata.yaml: not_included`
  (Luật 52/2026/QH16).
- **Context:** retrieved clauses grouped by Điều (groups ordered by best rank, clauses by
  position); heading and câu dẫn written once per Điều; each clause keeps its chunk id.
- **Generation:** Claude via the official SDK behind `LLMProvider`, structured output
  (JSON schema: `answer`, `citations` = chunk ids, `refused`), adaptive thinking, effort
  from `LLM_EFFORT` (default `medium`), server-side refusal fallback enabled.
- **Citation check:** cited ids not in the context are removed and reported in
  `rejected_citations`; an answer left with no valid citation becomes a refusal
  (`no_valid_citation`). Citations in the response carry chunk id, Điều, Khoản, Điều
  title, câu dẫn, content and `source_page` (never the tokenised download URL).
- **Response** also carries per-step latency (embed, retrieve, filter, llm, total) and
  LLM input/output tokens. `/ready` is separate from `/health` and turns 200 only when
  the providers are loaded and the store has chunks for the current embedding key.

## Consequences
- No similarity threshold yet: out-of-scope questions always reach the LLM with 8
  chunks, and refusal depends on the prompt. The threshold is chosen on the dev set.
- Older wordings of amended clauses are not stored, so questions about those clauses
  for earlier dates are refused rather than answered from the new text.
- Re-embedding after a model change is automatic but takes the full corpus.
