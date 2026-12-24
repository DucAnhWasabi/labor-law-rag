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
    "RERANKER_PROVIDER",
    "ANTHROPIC_API_KEY",
    "OPENAI_API_KEY",
)


@pytest.fixture(autouse=True)
def _fake_providers(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in _PROVIDER_ENV:
        monkeypatch.delenv(name, raising=False)
    get_settings.cache_clear()
