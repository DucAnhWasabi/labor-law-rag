"""Application settings. Values are read from environment variables only."""

from functools import lru_cache

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # No env_file: secrets must come from the process environment
    # (docker compose injects .env; locally, export variables or use a tool like direnv).
    model_config = SettingsConfigDict(case_sensitive=False, extra="ignore")

    database_url: str = "postgresql+psycopg://laborlaw:laborlaw@localhost:5432/laborlaw"
    log_level: str = "info"
    # Comma-separated list, e.g. "http://localhost:5173,http://127.0.0.1:5173"
    cors_origins: str = "http://localhost:5173"

    embedding_provider: str = "fake"
    embedding_model: str = ""
    embedding_dim: int = 1024

    llm_provider: str = "fake"
    llm_model: str = ""

    reranker_provider: str = "fake"
    reranker_model: str = ""

    anthropic_api_key: SecretStr | None = None
    openai_api_key: SecretStr | None = None

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
