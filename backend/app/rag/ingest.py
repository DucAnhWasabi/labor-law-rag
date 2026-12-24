"""Idempotent ingestion: parse the law, embed changed chunks, upsert into Postgres.

python -m app.rag.ingest

A chunk is re-embedded only if its embed_text or the embedding identity
(provider/model/revision, stored with every vector) changed; other field changes
update the row only. Rows no longer produced by the parser are deleted.
Non-searchable chunks are stored without an embedding.
"""

from __future__ import annotations

import hashlib
import json
import logging
import sys
import time
from dataclasses import dataclass, field

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.db import get_engine
from app.law.chunks import Chunk, build_chunks
from app.law.loader import load_law
from app.providers import EmbeddingIdentity, EmbeddingProvider, get_embedding_provider
from app.rag.store import VECTOR_DIM, ChunkRow, row_fields

log = logging.getLogger(__name__)


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def row_hash(c: Chunk) -> str:
    return _sha(json.dumps(row_fields(c), ensure_ascii=False, sort_keys=True, default=str))


@dataclass(frozen=True)
class Existing:
    row_hash: str
    embed_text_hash: str | None
    identity: EmbeddingIdentity | None  # None: no vector stored


@dataclass
class IngestPlan:
    write: list[Chunk] = field(default_factory=list)  # insert or update the row
    embed: list[Chunk] = field(default_factory=list)  # subset of `write` needing vectors
    delete: list[str] = field(default_factory=list)
    unchanged: int = 0


def plan_ingest(
    chunks: list[Chunk], existing: dict[str, Existing], identity: EmbeddingIdentity
) -> IngestPlan:
    plan = IngestPlan()
    for c in chunks:
        old = existing.get(c.chunk_id)
        if c.searchable:
            needs_embed = (
                old is None or old.identity != identity or old.embed_text_hash != _sha(c.embed_text)
            )
        else:
            needs_embed = False
        stale_vector = (not c.searchable) and old is not None and old.identity is not None
        if old is None or old.row_hash != row_hash(c) or needs_embed or stale_vector:
            plan.write.append(c)
            if needs_embed:
                plan.embed.append(c)
        else:
            plan.unchanged += 1
    wanted = {c.chunk_id for c in chunks}
    plan.delete = sorted(set(existing) - wanted)
    return plan


def ingest(session: Session, chunks: list[Chunk], embedder: EmbeddingProvider) -> IngestPlan:
    if embedder.dim != VECTOR_DIM:
        raise ValueError(f"Embedding dim {embedder.dim} != column dim {VECTOR_DIM}")
    rows = session.execute(
        select(
            ChunkRow.chunk_id,
            ChunkRow.row_hash,
            ChunkRow.embed_text_hash,
            ChunkRow.embedding_provider,
            ChunkRow.embedding_model,
            ChunkRow.embedding_revision,
        )
    )
    existing = {
        r.chunk_id: Existing(
            r.row_hash,
            r.embed_text_hash,
            EmbeddingIdentity(r.embedding_provider, r.embedding_model, r.embedding_revision)
            if r.embedding_provider is not None
            else None,
        )
        for r in rows
    }
    ident = embedder.identity
    plan = plan_ingest(chunks, existing, ident)
    vectors = dict(
        zip(
            (c.chunk_id for c in plan.embed),
            embedder.embed([c.embed_text for c in plan.embed]) if plan.embed else [],
            strict=True,
        )
    )
    for c in plan.write:
        row = session.get(ChunkRow, c.chunk_id) or ChunkRow(chunk_id=c.chunk_id)
        for k, v in row_fields(c).items():
            setattr(row, k, v)
        row.row_hash = row_hash(c)
        if c.chunk_id in vectors:
            row.embedding = vectors[c.chunk_id]
            row.embedding_provider = ident.provider
            row.embedding_model = ident.model
            row.embedding_revision = ident.revision
            row.embed_text_hash = _sha(c.embed_text)
        elif not c.searchable:
            row.embedding = None
            row.embedding_provider = None
            row.embedding_model = None
            row.embedding_revision = None
            row.embed_text_hash = None
        session.add(row)
    if plan.delete:
        session.execute(delete(ChunkRow).where(ChunkRow.chunk_id.in_(plan.delete)))
    session.commit()
    return plan


def main(settings: Settings | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    s = settings or get_settings()
    loaded = load_law(s.law_raw_dir)
    chunks = build_chunks(loaded.law, loaded.meta)
    embedder = get_embedding_provider(s)
    t0 = time.perf_counter()
    with Session(get_engine()) as session:
        plan = ingest(session, chunks, embedder)
    print(
        f"chunks={len(chunks)} written={len(plan.write)} embedded={len(plan.embed)} "
        f"deleted={len(plan.delete)} unchanged={plan.unchanged} "
        f"embedding={embedder.identity.key} seconds={time.perf_counter() - t0:.1f}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
