"""Manual end-to-end run with the configured providers (not an eval; produces no metric).

python -m app.rag.smoke                         # the 6 C1 questions, as_of = today (VN)
python -m app.rag.smoke --as-of 2025-06-01 "Câu hỏi?"
python -m app.rag.smoke --retrieval-only        # embedding + top-k only, no LLM call

Prints the full /ask response and the top-k with scores; chunks whose embed_text is
shorter than SHORT_TOKENS tokens are flagged.
"""

from __future__ import annotations

import argparse
import datetime as dt
import sys

from app.config import get_settings
from app.law.report import count_tokens
from app.rag.schemas import Latency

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
        from app.rag.service import build_pipeline

        pipeline = build_pipeline(s)

    for q in args.questions or QUESTIONS:
        print("=" * 100)
        print(f"Q: {q}")
        lat = Latency()
        if args.retrieval_only:
            hits = pipeline.retrieve(q, lat)
            rows = [(h.rank, h.score, h.chunk) for h in hits]
        else:
            resp = pipeline.ask(q, args.as_of)
            lat = resp.latency_ms
            print(resp.model_dump_json(indent=2))
            chunks = _chunks(pipeline, [h.chunk_id for h in resp.retrieval])
            rows = [(h.rank, h.score, chunks[h.chunk_id]) for h in resp.retrieval]
        print(f"embed_ms={lat.embed_ms} retrieve_ms={lat.retrieve_ms}")
        tokens = count_tokens([c.embed_text for *_, c in rows])
        print(f"-- top-{len(rows)} (cosine; tokens = embed_text, bge-m3 tokenizer) --")
        for (rank, score, c), n in zip(rows, tokens, strict=True):
            flag = f"  [SHORT <{SHORT_TOKENS} tok]" if n < SHORT_TOKENS else ""
            head = c.content[:100].replace("\n", " / ")
            print(f"{rank:>2}  {score:.4f}  {c.chunk_id:<9} {n:>4} tok  {c.heading}{flag}")
            print(f"    {head}")
    return 0


def _chunks(pipeline, ids: list[str]) -> dict:
    from sqlalchemy import select
    from sqlalchemy.orm import Session

    from app.rag.store import ChunkRow, to_chunk

    with Session(pipeline.retriever.engine) as s:
        rows = s.execute(select(ChunkRow).where(ChunkRow.chunk_id.in_(ids))).scalars()
        return {r.chunk_id: to_chunk(r) for r in rows}


if __name__ == "__main__":
    sys.exit(main())
