"""Dense retrieval: exact cosine search over searchable chunks.

Safety latch: before searching, the store must hold vectors of exactly one embedding
identity (provider, model, revision), equal to the configured provider's, for every
searchable chunk. Otherwise nothing is searched: mixing vector spaces gives
meaningless scores.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol

from sqlalchemy import Engine, func, select
from sqlalchemy.orm import Session

from app.law.chunks import Chunk
from app.providers import EmbeddingIdentity
from app.rag.store import ChunkRow, to_chunk


@dataclass(frozen=True)
class ScoredChunk:
    chunk: Chunk
    score: float  # cosine similarity
    rank: int  # 1-based


@dataclass(frozen=True)
class StoreStatus:
    expected: EmbeddingIdentity
    searchable: int  # searchable chunks in the store
    # Embedded chunks per identity found in the store (searchable or not).
    vectors: dict[EmbeddingIdentity, int] = field(default_factory=dict)

    @property
    def matching(self) -> int:
        return self.vectors.get(self.expected, 0)

    @property
    def foreign(self) -> dict[EmbeddingIdentity, int]:
        return {k: v for k, v in self.vectors.items() if k != self.expected}

    @property
    def ok(self) -> bool:
        return self.searchable > 0 and not self.foreign and self.matching == self.searchable

    def problem(self) -> str | None:
        if self.ok:
            return None
        if self.searchable == 0:
            return "store is empty: run ingestion"
        if self.foreign:
            found = ", ".join(f"{k.key} ({v})" for k, v in self.foreign.items())
            return (
                f"store holds vectors of another embedding: {found}; expected {self.expected.key}"
            )
        return (
            f"{self.searchable - self.matching} of {self.searchable} searchable chunks "
            f"have no {self.expected.key} vector: run ingestion"
        )


class EmbeddingMismatchError(RuntimeError):
    """The store's vectors do not match the configured embedding provider."""


class Retriever(Protocol):
    def status(self) -> StoreStatus:
        """What the store holds, compared with the configured embedding identity."""
        ...

    def search(self, vector: list[float], k: int) -> list[ScoredChunk]:
        """Top-k searchable chunks by cosine similarity, best first.

        Raises EmbeddingMismatchError when status() is not ok.
        """
        ...


class PgVectorRetriever:
    """Exact search (no ANN index): ORDER BY cosine distance over every row."""

    def __init__(self, engine: Engine, identity: EmbeddingIdentity) -> None:
        self.engine = engine
        self.identity = identity

    def status(self) -> StoreStatus:
        with Session(self.engine) as s:
            searchable = s.execute(
                select(func.count()).select_from(ChunkRow).where(ChunkRow.searchable.is_(True))
            ).scalar_one()
            groups = s.execute(
                select(
                    ChunkRow.embedding_provider,
                    ChunkRow.embedding_model,
                    ChunkRow.embedding_revision,
                    func.count(),
                )
                .where(ChunkRow.embedding.is_not(None))
                .group_by(
                    ChunkRow.embedding_provider,
                    ChunkRow.embedding_model,
                    ChunkRow.embedding_revision,
                )
            ).all()
        return StoreStatus(
            expected=self.identity,
            searchable=searchable,
            vectors={EmbeddingIdentity(p, m, r): n for p, m, r, n in groups},
        )

    def search(self, vector: list[float], k: int) -> list[ScoredChunk]:
        problem = self.status().problem()
        if problem:
            raise EmbeddingMismatchError(problem)
        distance = ChunkRow.embedding.cosine_distance(vector)
        stmt = (
            select(ChunkRow, distance.label("d"))
            .where(
                ChunkRow.searchable.is_(True),
                ChunkRow.embedding_provider == self.identity.provider,
                ChunkRow.embedding_model == self.identity.model,
                ChunkRow.embedding_revision == self.identity.revision,
            )
            .order_by(distance)
            .limit(k)
        )
        with Session(self.engine) as s:
            rows = s.execute(stmt).all()
        return [
            ScoredChunk(chunk=to_chunk(r), score=1.0 - float(d), rank=i)
            for i, (r, d) in enumerate(rows, start=1)
        ]


class InMemoryRetriever:
    """Same contract over a list of chunks; for tests and offline runs."""

    def __init__(
        self, chunks: list[Chunk], vectors: list[list[float]], identity: EmbeddingIdentity
    ) -> None:
        self._pairs = [(c, v) for c, v in zip(chunks, vectors, strict=True) if c.searchable]
        self.identity = identity

    def status(self) -> StoreStatus:
        n = len(self._pairs)
        return StoreStatus(self.identity, n, {self.identity: n} if n else {})

    def search(self, vector: list[float], k: int) -> list[ScoredChunk]:
        scored = sorted(
            ((sum(a * b for a, b in zip(v, vector, strict=True)), c) for c, v in self._pairs),
            key=lambda t: (-t[0], t[1].ordinal),
        )
        return [ScoredChunk(chunk=c, score=s, rank=i) for i, (s, c) in enumerate(scored[:k], 1)]
