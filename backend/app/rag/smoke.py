"""Manual end-to-end run with the configured providers (not an eval; produces no metric).

python -m app.rag.smoke                         # the 6 C1 questions, as_of = today (VN)
python -m app.rag.smoke --as-of 2025-06-01 "Câu hỏi?"
python -m app.rag.smoke --retrieval-only        # embedding + top-k only, no LLM call
python -m app.rag.smoke --no-cache              # always call the LLM

Prints the answer fields and the top-k with scores; chunks whose embed_text is
shorter than SHORT_TOKENS tokens are flagged. LLM calls are paced under
LLM_TOKENS_PER_MINUTE / LLM_REQUESTS_PER_MINUTE and answers are cached in
LLM_CACHE_DIR (see app/rag/llm_runtime.py); /ask uses neither.
"""

from __future__ import annotations

import argparse
import datetime as dt
import sys

from app.config import get_settings
from app.law.report import count_tokens
from app.providers import LLMError, LLMQuotaExceededError
from app.rag.llm_runtime import CachingLLM, PacedLLM
from app.rag.schemas import Latency, LLMAnswer

SHORT_TOKENS = 25

QUESTIONS = [
    "Thử việc tối đa bao lâu?",
    "Sinh con thứ hai được nghỉ thai sản mấy tháng?",
    "Tôi muốn nghỉ việc thì phải báo trước bao nhiêu ngày?",
    "Công ty giữ bằng đại học bản gốc của tôi có đúng luật không?",
    "Lương tối thiểu vùng 1 hiện nay là bao nhiêu?",
    "Thời tiết Hà Nội hôm nay?",
]


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("questions", nargs="*")
    ap.add_argument("--as-of", type=dt.date.fromisoformat)
    ap.add_argument("--retrieval-only", action="store_true")
    ap.add_argument("--no-cache", action="store_true")
    args = ap.parse_args()

    s = get_settings()
    if args.retrieval_only:
        from app.db import get_engine
        from app.law.metadata import load_metadata
        from app.providers import get_embedding_provider
        from app.providers.fake import FakeLLM
        from app.rag.pipeline import AskPipeline
        from app.rag.retrieval import PgVectorRetriever

        embedder = get_embedding_provider(s)
        pipeline = AskPipeline(
            embedder=embedder,
            retriever=PgVectorRetriever(get_engine(), embedder.identity),
            llm=FakeLLM(),
            meta=load_metadata(s.law_raw_dir),
            top_k=s.retrieval_top_k,
        )
    else:
        pipeline = _batch_pipeline(s, use_cache=not args.no_cache)

    for q in args.questions or QUESTIONS:
        print("=" * 100)
        print(f"Q: {q}")
        lat = Latency()
        if args.retrieval_only:
            hits = pipeline.retrieve(q, lat)
            rows = [(h.rank, h.score, h.chunk) for h in hits]
        else:
            try:
                resp = pipeline.ask(q, args.as_of)
            except LLMQuotaExceededError as e:
                print(f"DAILY QUOTA EXHAUSTED (not a refusal), stopping: {e}")
                return 2
            except LLMError as e:
                print(f"LLM ERROR ({type(e).__name__}, not a refusal): {e}")
                continue
            lat = resp.latency_ms
            _print_answer(resp)
            chunks = _chunks(pipeline, [h.chunk_id for h in resp.retrieval])
            rows = [(h.rank, h.score, chunks[h.chunk_id]) for h in resp.retrieval]
        if args.retrieval_only:
            print(f"embed_ms={lat.embed_ms} retrieve_ms={lat.retrieve_ms}")
        tokens = count_tokens([c.embed_text for *_, c in rows])
        print(f"-- top-{len(rows)} (cosine; tokens = embed_text, bge-m3 tokenizer) --")
        for (rank, score, c), n in zip(rows, tokens, strict=True):
            flag = f"  [SHORT <{SHORT_TOKENS} tok]" if n < SHORT_TOKENS else ""
            head = c.content[:100].replace("\n", " / ")
            print(f"{rank:>2}  {score:.4f}  {c.chunk_id:<9} {n:>4} tok  {c.heading}{flag}")
            print(f"    {head}")
    llm = pipeline.llm
    if isinstance(llm, CachingLLM):
        paced = llm.inner
        print("=" * 100)
        print(f"LLM cache: {llm.hits} hit(s), {llm.misses} miss(es); dir={llm.cache_dir}")
        if isinstance(paced, PacedLLM):
            print(f"pacing wait total: {paced.waited_seconds:.1f}s")
    return 0


def _batch_pipeline(s, *, use_cache: bool):
    from app.rag.service import build_pipeline

    pipeline = build_pipeline(s)
    if not (s.llm_tokens_per_minute or s.llm_requests_per_minute):
        print("WARNING: pacing is off (LLM_TOKENS_PER_MINUTE / LLM_REQUESTS_PER_MINUTE = 0)")
    paced = PacedLLM(
        pipeline.llm,
        tokens_per_minute=s.llm_tokens_per_minute,
        requests_per_minute=s.llm_requests_per_minute,
    )
    pipeline.llm = CachingLLM(paced, s.llm_cache_dir, validator=_valid) if use_cache else paced
    return pipeline


def _valid(text: str) -> bool:
    try:
        LLMAnswer.model_validate_json(text)
    except ValueError:
        return False
    return True


def _print_answer(r) -> None:
    print(f"as_of: {r.as_of}")
    print(f"refused: {r.refused}   refusal_reason: {r.refusal_reason}")
    print("answer:")
    print(r.answer)
    print(f"citations: {[c.citation + ' (' + c.chunk_id + ')' for c in r.citations]}")
    if r.rejected_citations:
        print(f"rejected_citations: {r.rejected_citations}")
    print(f"warnings: {r.warnings}")
    lat = r.latency_ms
    print(
        f"latency_ms: embed={lat.embed_ms} retrieve={lat.retrieve_ms} filter={lat.filter_ms} "
        f"llm={lat.llm_ms} pacing_wait={lat.pacing_wait_ms} total={lat.total_ms}"
    )
    u = r.llm_usage
    if u:
        print(
            f"llm: model={u.model} input_tokens={u.input_tokens} "
            f"output_tokens={u.output_tokens} cached={u.cached}"
        )


def _chunks(pipeline, ids: list[str]) -> dict:
    from sqlalchemy import select
    from sqlalchemy.orm import Session

    from app.rag.store import ChunkRow, to_chunk

    with Session(pipeline.retriever.engine) as s:
        rows = s.execute(select(ChunkRow).where(ChunkRow.chunk_id.in_(ids))).scalars()
        return {r.chunk_id: to_chunk(r) for r in rows}


if __name__ == "__main__":
    sys.exit(main())
