"""Provider interfaces. Application code depends on these, never on vendor SDKs."""

from dataclasses import dataclass
from typing import Protocol, runtime_checkable


@runtime_checkable
class EmbeddingProvider(Protocol):
    dim: int

    def embed(self, texts: list[str]) -> list[list[float]]:
        """Return one vector of length `dim` per input text."""
        ...


@dataclass(frozen=True)
class ChatMessage:
    role: str  # "system" | "user" | "assistant"
    content: str


@runtime_checkable
class LLMProvider(Protocol):
    def generate(self, messages: list[ChatMessage], *, max_tokens: int = 1024) -> str:
        """Return the model's text completion for the conversation."""
        ...


@dataclass(frozen=True)
class RerankResult:
    index: int  # position in the input `documents` list
    score: float


@runtime_checkable
class RerankerProvider(Protocol):
    def rerank(self, query: str, documents: list[str]) -> list[RerankResult]:
        """Return results sorted by descending relevance."""
        ...
