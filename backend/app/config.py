"""Application settings. Values are read from environment variables only."""

from functools import lru_cache
from pathlib import Path

from pydantic import SecretStr, field_validator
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
    # Reasoning effort: Claude `output_config.effort` (low..max) or OpenAI-compatible
    # `reasoning_effort` (low | medium | high). Empty: not sent.
    llm_effort: str = "medium"
    llm_max_tokens: int = 16000
    # Answer system prompt: v1 (baseline) | g1 (stage 3B, G1). See app/rag/prompt.py.
    answer_prompt: str = "v1"
    # G3 (ADR 0016): check the draft idea by idea with one more call to the answer LLM.
    answer_verify: bool = False
    verify_max_tokens: int = 16000
    # OpenAI-compatible endpoint (Groq, Ollama, ...).
    llm_base_url: str = ""
    llm_api_key: SecretStr | None = None
    llm_json_strict: bool = True
    llm_timeout_seconds: float = 120.0
    # HTTP 429: retries and the longest retry-after we are willing to wait.
    llm_max_retries: int = 3
    llm_max_retry_wait_seconds: float = 60.0
    # Client-side pacing for smoke/eval runs only (0 = off). /ask never paces.
    llm_tokens_per_minute: int = 0
    llm_requests_per_minute: int = 0
    # Cache of LLM answers for smoke/eval runs only. /ask never uses it.
    llm_cache_dir: Path = Path(__file__).resolve().parents[2] / "eval" / "cache" / "llm"

    # LLM judge for the eval suite (app.evaluation). Configured apart from the answer
    # model and must be of a different model family. Empty key / base URL / timeouts
    # fall back to nothing: set them explicitly.
    judge_provider: str = "fake"
    judge_model: str = ""
    judge_base_url: str = ""
    judge_api_key: SecretStr | None = None
    judge_effort: str = "medium"
    judge_max_tokens: int = 4000
    judge_json_strict: bool = True
    judge_tokens_per_minute: int = 0
    judge_requests_per_minute: int = 0

    # Eval datasets, runs and cache. Default: <repo>/eval.
    eval_dir: Path = Path(__file__).resolve().parents[2] / "eval"

    # Number of chunks retrieved per question (exact cosine search).
    retrieval_top_k: int = 8

    # Prometheus metrics on a port of their own, all interfaces; 0 = off.
    metrics_port: int = 0

    # --- /ask in production (ADR 0019). None of these changes a prompt or an answer. ---
    # Whole request, and how long to wait for a free worker.
    ask_timeout_seconds: float = 45.0
    ask_queue_timeout_seconds: float = 5.0
    ask_max_concurrency: int = 4
    # Per LLM call on /ask, instead of LLM_TIMEOUT_SECONDS / LLM_MAX_RETRIES / ..._WAIT,
    # which are sized for batch runs.
    ask_llm_timeout_seconds: float = 30.0
    ask_llm_max_retries: int = 1
    ask_llm_max_retry_wait_seconds: float = 5.0
    # Per IP; 0 = off.
    ask_rate_per_minute: int = 5
    ask_rate_per_day: int = 40
    read_rate_per_minute: int = 60
    feedback_rate_per_minute: int = 10
    # Proxies in front of the API that append to X-Forwarded-For (0: header is ignored).
    trusted_proxy_count: int = 0
    max_body_bytes: int = 65536
    # Last 24 hours, all users. Groq free tier: 200K tokens and 100 requests (ADR 0007).
    llm_daily_token_budget: int = 150_000
    llm_daily_request_budget: int = 80
    answer_cache_ttl_seconds: float = 86400.0  # 0 = off
    answer_cache_max_entries: int = 500

    # Shown when the daily budget is used up, so that visitors still see the product.
    # Empty: no link.
    demo_video_url: str = ""

    reranker_provider: str = "fake"
    reranker_model: str = ""
    # Pinned Hugging Face commit of the reranker (required by bge-reranker-v2-m3).
    reranker_model_revision: str = ""
    # "" (full precision) | int8 (dynamic int8 quantization of the Linear layers, CPU).
    reranker_quantize: str = ""

    anthropic_api_key: SecretStr | None = None
    openai_api_key: SecretStr | None = None

    @field_validator("demo_video_url")
    @classmethod
    def _https_only(cls, v: str) -> str:
        v = v.strip()
        if v and not v.startswith("https://"):  # it becomes a link on the page
            raise ValueError("DEMO_VIDEO_URL must start with https://")
        return v

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
