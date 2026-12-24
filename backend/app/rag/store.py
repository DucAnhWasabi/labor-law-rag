"""ORM table holding chunks and their embeddings (schema: Alembic 0002)."""

from __future__ import annotations

import datetime as dt

from pgvector.sqlalchemy import Vector
from sqlalchemy import Boolean, Date, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base
from app.law.chunks import Chunk

# Fixed by the migration; must equal EMBEDDING_DIM.
VECTOR_DIM = 1024


class ChunkRow(Base):
    __tablename__ = "chunks"

    chunk_id: Mapped[str] = mapped_column(String(32), primary_key=True)
    ordinal: Mapped[int] = mapped_column(Integer)
    chapter: Mapped[str] = mapped_column(String(16))
    chapter_title: Mapped[str] = mapped_column(Text)
    section: Mapped[int | None] = mapped_column(Integer)
    article: Mapped[int] = mapped_column(Integer)
    article_title: Mapped[str] = mapped_column(Text)
    heading: Mapped[str] = mapped_column(Text)
    intro: Mapped[str] = mapped_column(Text)
    clause: Mapped[str | None] = mapped_column(String(8))
    content: Mapped[str] = mapped_column(Text)
    embed_text: Mapped[str] = mapped_column(Text)
    document_number: Mapped[str] = mapped_column(String(32))
    consolidated_number: Mapped[str] = mapped_column(String(32))
    text_effective_from: Mapped[dt.date] = mapped_column(Date)
    change_type: Mapped[str | None] = mapped_column(String(16))
    amended_points: Mapped[list[str]] = mapped_column(JSONB)
    amended_by: Mapped[list[str]] = mapped_column(JSONB)
    searchable: Mapped[bool] = mapped_column(Boolean)
    source_page: Mapped[str] = mapped_column(Text)
    # sha256 over every stored field except the embedding; detects metadata changes.
    row_hash: Mapped[str] = mapped_column(String(64))
    # Vector space of the embedding (EmbeddingIdentity); all NULL iff embedding is NULL.
    embedding_provider: Mapped[str | None] = mapped_column(String(32))
    embedding_model: Mapped[str | None] = mapped_column(Text)
    embedding_revision: Mapped[str | None] = mapped_column(String(64))
    embed_text_hash: Mapped[str | None] = mapped_column(String(64))
    embedding: Mapped[list[float] | None] = mapped_column(Vector(VECTOR_DIM))


def row_fields(c: Chunk) -> dict:
    """Column values of a chunk, without hashes and embedding."""
    return dict(
        chunk_id=c.chunk_id,
        ordinal=c.ordinal,
        chapter=c.chapter,
        chapter_title=c.chapter_title,
        section=c.section,
        article=c.article,
        article_title=c.article_title,
        heading=c.heading,
        intro=c.intro,
        clause=c.clause,
        content=c.content,
        embed_text=c.embed_text,
        document_number=c.document_number,
        consolidated_number=c.consolidated_number,
        text_effective_from=c.text_effective_from,
        change_type=c.change_type,
        amended_points=list(c.amended_points),
        amended_by=list(c.amended_by),
        searchable=c.searchable,
        source_page=c.source_page,
    )


def to_chunk(r: ChunkRow) -> Chunk:
    return Chunk(
        chunk_id=r.chunk_id,
        ordinal=r.ordinal,
        chapter=r.chapter,
        chapter_title=r.chapter_title,
        section=r.section,
        article=r.article,
        article_title=r.article_title,
        heading=r.heading,
        intro=r.intro,
        clause=r.clause,
        content=r.content,
        document_number=r.document_number,
        consolidated_number=r.consolidated_number,
        text_effective_from=r.text_effective_from,
        change_type=r.change_type,  # type: ignore[arg-type]
        amended_points=tuple(r.amended_points),
        amended_by=tuple(r.amended_by),
        searchable=r.searchable,
        source_page=r.source_page,
    )
