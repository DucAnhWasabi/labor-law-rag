"""Test isolation: tests use fake providers whatever the shell or .env sets.

Without this, `docker compose run api pytest` with EMBEDDING_PROVIDER=bge-m3 or
LLM_PROVIDER=anthropic in .env would load real models or need real keys.
"""

import pytest

from app.config import get_settings

_PROVIDER_ENV = (
    "EMBEDDING_PROVIDER",
    "EMBEDDING_DIM",
    "LLM_PROVIDER",
    "LLM_MODEL",
    "LLM_EFFORT",
    "LLM_MAX_TOKENS",
    "LLM_BASE_URL",
    "LLM_API_KEY",
    "LLM_CACHE_DIR",
    "LLM_TOKENS_PER_MINUTE",
    "LLM_REQUESTS_PER_MINUTE",
    "RERANKER_PROVIDER",
    "JUDGE_PROVIDER",
    "JUDGE_MODEL",
    "JUDGE_BASE_URL",
    "JUDGE_API_KEY",
    "JUDGE_EFFORT",
    "JUDGE_TOKENS_PER_MINUTE",
    "JUDGE_REQUESTS_PER_MINUTE",
    "ANTHROPIC_API_KEY",
    "OPENAI_API_KEY",
    "ASK_TIMEOUT_SECONDS",
    "ASK_QUEUE_TIMEOUT_SECONDS",
    "ASK_MAX_CONCURRENCY",
    "ASK_RATE_PER_MINUTE",
    "ASK_RATE_PER_DAY",
    "READ_RATE_PER_MINUTE",
    "FEEDBACK_RATE_PER_MINUTE",
    "TRUSTED_PROXY_COUNT",
    "MAX_BODY_BYTES",
    "LLM_DAILY_TOKEN_BUDGET",
    "LLM_DAILY_REQUEST_BUDGET",
    "ANSWER_CACHE_TTL_SECONDS",
    "ANSWER_CACHE_MAX_ENTRIES",
    "METRICS_PORT",
)


@pytest.fixture(autouse=True)
def _fake_providers(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in _PROVIDER_ENV:
        monkeypatch.delenv(name, raising=False)
    get_settings.cache_clear()
