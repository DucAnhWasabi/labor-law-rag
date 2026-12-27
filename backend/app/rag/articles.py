"""Whole articles, verbatim from the store, for GET /articles/{number}."""

from __future__ import annotations

from typing import Protocol

from sqlalchemy import Engine, select
from sqlalchemy.orm import Session

from app.law.chunks import Chunk
from app.rag.store import ChunkRow, to_chunk


class ArticleStore(Protocol):
    def get(self, number: int) -> list[Chunk]:
        """The chunks of the Điều in the order of the law; empty if there is none."""
        ...


class PgArticleStore:
    def __init__(self, engine: Engine) -> None:
        self.engine = engine

    def get(self, number: int) -> list[Chunk]:
        stmt = select(ChunkRow).where(ChunkRow.article == number).order_by(ChunkRow.ordinal)
        with Session(self.engine) as s:
            return [to_chunk(r) for r in s.scalars(stmt)]


class InMemoryArticleStore:
    def __init__(self, chunks: list[Chunk]) -> None:
        self._chunks = sorted(chunks, key=lambda c: c.ordinal)

    def get(self, number: int) -> list[Chunk]:
        return [c for c in self._chunks if c.article == number]
