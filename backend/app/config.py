"""Application settings. Values are read from environment variables only."""

from functools import lru_cache
from pathlib import Path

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

    # Folder holding the law .docx and metadata.yaml. Default: <repo>/data/raw.
    law_raw_dir: Path = Path(__file__).resolve().parents[2] / "data" / "raw"

    embedding_provider: str = "fake"
    embedding_model: str = "BAAI/bge-m3"
    # Pinned Hugging Face commit, so tokenizer/model never change silently.
    embedding_model_revision: str = "5617a9f61b028005a4858fdac845db406aefb181"
    embedding_dim: int = 1024
    embedding_batch_size: int = 8

    llm_provider: str = "fake"
    llm_model: str = ""
    # Claude effort level (low | medium | high | xhigh | max).
    llm_effort: str = "medium"
    llm_max_tokens: int = 16000

    # Number of chunks retrieved per question (exact cosine search).
    retrieval_top_k: int = 8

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
