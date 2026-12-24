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
            retriever=PgVectorRetriever(get_engine(), embedder.key),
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
        if args.retrieval_only:
            hits = pipeline.retrieve(q, Latency())
            ids = [(h.rank, h.chunk.chunk_id, h.score, h.chunk.embed_text) for h in hits]
        else:
            resp = pipeline.ask(q, args.as_of)
            print(resp.model_dump_json(indent=2))
            texts = _embed_texts(pipeline, [h.chunk_id for h in resp.retrieval])
            ids = [(h.rank, h.chunk_id, h.score, texts[h.chunk_id]) for h in resp.retrieval]
        tokens = count_tokens([t for *_, t in ids])
        print(f"-- top-{len(ids)} (cosine) --")
        for (rank, cid, score, _), n in zip(ids, tokens, strict=True):
            flag = f"  <-- SHORT (<{SHORT_TOKENS} tokens)" if n < SHORT_TOKENS else ""
            print(f"  {rank:>2}  {cid:<10} {score:.4f}  {n:>4} tok{flag}")
    return 0


def _embed_texts(pipeline, ids: list[str]) -> dict[str, str]:
    from sqlalchemy import select
    from sqlalchemy.orm import Session

    from app.rag.store import ChunkRow

    with Session(pipeline.retriever.engine) as s:
        rows = s.execute(
            select(ChunkRow.chunk_id, ChunkRow.embed_text).where(ChunkRow.chunk_id.in_(ids))
        )
        return dict(rows.all())


if __name__ == "__main__":
    sys.exit(main())
