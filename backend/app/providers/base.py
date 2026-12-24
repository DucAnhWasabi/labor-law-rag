"""Provider interfaces. Application code depends on these, never on vendor SDKs."""

from dataclasses import dataclass
from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class EmbeddingProvider(Protocol):
    dim: int
    # Identifies the vector space (provider, model, revision). Vectors with different
    # keys must never be compared.
    key: str

    def embed(self, texts: list[str]) -> list[list[float]]:
        """Return one L2-normalised vector of length `dim` per input text."""
        ...


@dataclass(frozen=True)
class ChatMessage:
    role: str  # "user" | "assistant"
    content: str


@dataclass(frozen=True)
class LLMResponse:
    text: str  # JSON text when a schema was given
    input_tokens: int
    output_tokens: int
    model: str
    # "end_turn" on success; "refusal" when the model's safety layer declined.
    stop_reason: str


class LLMError(RuntimeError):
    """The LLM call failed or returned something unusable (truncated, no text)."""


@runtime_checkable
class LLMProvider(Protocol):
    def generate(
        self,
        system: str,
        messages: list[ChatMessage],
        *,
        json_schema: dict[str, Any] | None = None,
        max_tokens: int = 1024,
    ) -> LLMResponse:
        """Return the completion. With `json_schema`, `text` is JSON matching it."""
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
