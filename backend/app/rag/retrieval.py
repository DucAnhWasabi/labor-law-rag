"""Dense retrieval: exact cosine search over searchable chunks."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from sqlalchemy import Engine, func, select
from sqlalchemy.orm import Session

from app.law.chunks import Chunk
from app.rag.store import ChunkRow, to_chunk


@dataclass(frozen=True)
class ScoredChunk:
    chunk: Chunk
    score: float  # cosine similarity
    rank: int  # 1-based


class Retriever(Protocol):
    def search(self, vector: list[float], k: int) -> list[ScoredChunk]:
        """Top-k searchable chunks by cosine similarity, best first."""
        ...

    def count(self) -> int:
        """Number of searchable chunks embedded in the current vector space."""
        ...


class PgVectorRetriever:
    """Exact search (no ANN index): ORDER BY cosine distance over every row."""

    def __init__(self, engine: Engine, embedding_key: str) -> None:
        self.engine = engine
        self.embedding_key = embedding_key

    def _where(self, stmt):
        return stmt.where(
            ChunkRow.searchable.is_(True),
            ChunkRow.embedding_key == self.embedding_key,
            ChunkRow.embedding.is_not(None),
        )

    def search(self, vector: list[float], k: int) -> list[ScoredChunk]:
        distance = ChunkRow.embedding.cosine_distance(vector)
        stmt = self._where(select(ChunkRow, distance.label("d"))).order_by(distance).limit(k)
        with Session(self.engine) as s:
            rows = s.execute(stmt).all()
        return [
            ScoredChunk(chunk=to_chunk(r), score=1.0 - float(d), rank=i)
            for i, (r, d) in enumerate(rows, start=1)
        ]

    def count(self) -> int:
        with Session(self.engine) as s:
            return s.execute(self._where(select(func.count()).select_from(ChunkRow))).scalar_one()


class InMemoryRetriever:
    """Same contract over a list of chunks; for tests and offline runs."""

    def __init__(self, chunks: list[Chunk], vectors: list[list[float]]) -> None:
        pairs = [(c, v) for c, v in zip(chunks, vectors, strict=True) if c.searchable]
        self._pairs = pairs

    def search(self, vector: list[float], k: int) -> list[ScoredChunk]:
        scored = sorted(
            ((sum(a * b for a, b in zip(v, vector, strict=True)), c) for c, v in self._pairs),
            key=lambda t: (-t[0], t[1].ordinal),
        )
        return [ScoredChunk(chunk=c, score=s, rank=i) for i, (s, c) in enumerate(scored[:k], 1)]

    def count(self) -> int:
        return len(self._pairs)
