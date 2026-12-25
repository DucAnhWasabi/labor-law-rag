"""Config-driven provider factories.

To add a provider: implement the protocol in `base.py` in a new module and register
it in the matching `_*_REGISTRY` below. Select it via env var (e.g. LLM_PROVIDER).
"""

from collections.abc import Callable

from app.config import Settings, get_settings
from app.providers.base import (
    ChatMessage,
    EmbeddingIdentity,
    EmbeddingProvider,
    LLMError,
    LLMProvider,
    LLMQuotaExceededError,
    LLMRateLimitError,
    LLMResponse,
    LLMSchemaError,
    RerankerProvider,
    RerankResult,
)
from app.providers.fake import FakeEmbedding, FakeLLM, FakeReranker


class MissingSecretError(ValueError):
    pass


def _bge_m3(s: Settings) -> EmbeddingProvider:
    from app.providers.hf_embedding import BgeM3Embedding

    return BgeM3Embedding(
        model=s.embedding_model,
        revision=s.embedding_model_revision,
        dim=s.embedding_dim,
        batch_size=s.embedding_batch_size,
    )


def _bge_reranker(s: Settings) -> RerankerProvider:
    from app.providers.hf_reranker import BgeReranker

    return BgeReranker(
        model=s.reranker_model or "BAAI/bge-reranker-v2-m3",
        revision=s.reranker_model_revision,
        batch_size=s.embedding_batch_size,
        quantize=s.reranker_quantize,
    )


def _anthropic(s: Settings) -> LLMProvider:
    from app.providers.anthropic_llm import AnthropicLLM

    if s.anthropic_api_key is None or not s.anthropic_api_key.get_secret_value():
        raise MissingSecretError("ANTHROPIC_API_KEY is not set (LLM_PROVIDER=anthropic)")
    return AnthropicLLM(
        api_key=s.anthropic_api_key.get_secret_value(), model=s.llm_model, effort=s.llm_effort
    )


def _openai_compatible(s: Settings) -> LLMProvider:
    from app.providers.openai_compatible import OpenAICompatibleLLM

    key = s.llm_api_key.get_secret_value() if s.llm_api_key else None
    return OpenAICompatibleLLM(
        base_url=s.llm_base_url,
        model=s.llm_model,
        api_key=key or None,  # Ollama needs none
        reasoning_effort=s.llm_effort or None,
        strict=s.llm_json_strict,
        timeout=s.llm_timeout_seconds,
        max_retries=s.llm_max_retries,
        max_retry_wait=s.llm_max_retry_wait_seconds,
    )


_EMBEDDING_REGISTRY: dict[str, Callable[[Settings], EmbeddingProvider]] = {
    "fake": lambda s: FakeEmbedding(dim=s.embedding_dim),
    "bge-m3": _bge_m3,
}
_LLM_REGISTRY: dict[str, Callable[[Settings], LLMProvider]] = {
    "fake": lambda s: FakeLLM(),
    "anthropic": _anthropic,
    "openai_compatible": _openai_compatible,
}
_RERANKER_REGISTRY: dict[str, Callable[[Settings], RerankerProvider]] = {
    "fake": lambda s: FakeReranker(),
    "bge-reranker-v2-m3": _bge_reranker,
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
    "EmbeddingIdentity",
    "EmbeddingProvider",
    "LLMError",
    "LLMProvider",
    "LLMQuotaExceededError",
    "LLMRateLimitError",
    "LLMResponse",
    "LLMSchemaError",
    "MissingSecretError",
    "RerankResult",
    "RerankerProvider",
    "get_embedding_provider",
    "get_llm_provider",
    "get_reranker_provider",
]
