"""Offline, deterministic stub providers for tests and local wiring.

They carry no retrieval/generation logic and must not be used to produce metrics.
"""

from app.providers.base import ChatMessage, RerankResult


class FakeEmbedding:
    def __init__(self, dim: int) -> None:
        self.dim = dim

    def embed(self, texts: list[str]) -> list[list[float]]:
        return [[0.0] * self.dim for _ in texts]


class FakeLLM:
    def generate(self, messages: list[ChatMessage], *, max_tokens: int = 1024) -> str:
        return "[fake-llm]"


class FakeReranker:
    def rerank(self, query: str, documents: list[str]) -> list[RerankResult]:
        return [RerankResult(index=i, score=0.0) for i in range(len(documents))]
