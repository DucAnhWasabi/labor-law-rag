"""Config-driven provider factories.

To add a provider: implement the protocol in `base.py` in a new module and register
it in the matching `_*_REGISTRY` below. Select it via env var (e.g. LLM_PROVIDER).
"""

from collections.abc import Callable

from app.config import Settings, get_settings
from app.providers.base import (
    ChatMessage,
    EmbeddingProvider,
    LLMProvider,
    RerankerProvider,
    RerankResult,
)
from app.providers.fake import FakeEmbedding, FakeLLM, FakeReranker

_EMBEDDING_REGISTRY: dict[str, Callable[[Settings], EmbeddingProvider]] = {
    "fake": lambda s: FakeEmbedding(dim=s.embedding_dim),
}
_LLM_REGISTRY: dict[str, Callable[[Settings], LLMProvider]] = {
    "fake": lambda s: FakeLLM(),
}
_RERANKER_REGISTRY: dict[str, Callable[[Settings], RerankerProvider]] = {
    "fake": lambda s: FakeReranker(),
}


def _build[T](kind: str, name: str, registry: dict[str, Callable[[Settings], T]], s: Settings) -> T:
    try:
        factory = registry[name]
    except KeyError:
        known = ", ".join(sorted(registry))
        raise ValueError(f"Unknown {kind} provider '{name}'. Known: {known}") from None
    return factory(s)


def get_embedding_provider(settings: Settings | None = None) -> EmbeddingProvider:
    s = settings or get_settings()
    return _build("embedding", s.embedding_provider, _EMBEDDING_REGISTRY, s)


def get_llm_provider(settings: Settings | None = None) -> LLMProvider:
    s = settings or get_settings()
    return _build("llm", s.llm_provider, _LLM_REGISTRY, s)


def get_reranker_provider(settings: Settings | None = None) -> RerankerProvider:
    s = settings or get_settings()
    return _build("reranker", s.reranker_provider, _RERANKER_REGISTRY, s)


__all__ = [
    "ChatMessage",
    "EmbeddingProvider",
    "LLMProvider",
    "RerankResult",
    "RerankerProvider",
    "get_embedding_provider",
    "get_llm_provider",
    "get_reranker_provider",
]
