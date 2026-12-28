import logging
import threading
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import metrics
from app.api import errors
from app.api.ask import router as ask_router
from app.api.feedback import PgFeedbackStore
from app.api.feedback import router as feedback_router
from app.api.health import router as health_router
from app.api.law import router as law_router
from app.api.limits import BodySizeLimit
from app.api.runtime import Runtime
from app.config import Settings, get_settings
from app.db import get_engine
from app.law.metadata import load_metadata
from app.rag.articles import PgArticleStore
from app.rag.guard import Budget, GuardedLLM, PgLedger, SerialEmbedding
from app.rag.pipeline import AskPipeline

log = logging.getLogger(__name__)

# As long as a usual question. Not from the evaluation set; the vector is thrown away.
WARM_UP_TEXT = "Bộ luật Lao động quy định những nội dung gì và áp dụng cho những ai?"


def build_ask_pipeline(settings: Settings, budget: Budget) -> AskPipeline:
    """The frozen pipeline with the guards of /ask around its providers."""
    from app.rag.service import build_pipeline

    pipeline = build_pipeline(
        settings.model_copy(
            update={
                "llm_timeout_seconds": settings.ask_llm_timeout_seconds,
                "llm_max_retries": settings.ask_llm_max_retries,
                "llm_max_retry_wait_seconds": settings.ask_llm_max_retry_wait_seconds,
            }
        )
    )
    pipeline.llm = GuardedLLM(pipeline.llm, budget)
    if pipeline.verifier is not None:
        pipeline.verifier.llm = pipeline.llm
    pipeline.embedder = SerialEmbedding(pipeline.embedder)
    return pipeline


def _load_pipeline(app: FastAPI, settings: Settings) -> None:
    """Loads providers in the background so /health answers while the model loads."""
    try:
        budget = Budget(
            PgLedger(get_engine()),
            max_tokens=settings.llm_daily_token_budget,
            max_requests=settings.llm_daily_request_budget,
        )
        pipeline = build_ask_pipeline(settings, budget)
        # Weights are read from disk on first use: do that before /ready says yes, not
        # during the first question. Embedding only: no LLM call, no search.
        pipeline.embedder.embed([WARM_UP_TEXT])
        app.state.budget = budget
        metrics.BUDGET.budget = budget
        app.state.pipeline = pipeline
        log.info("pipeline loaded (embedding=%s)", app.state.pipeline.embedder.identity.key)
    except Exception as e:
        # Message only: never log settings or secrets.
        app.state.startup_error = f"{type(e).__name__}: {e}"
        log.error("pipeline failed to load: %s", app.state.startup_error)


def create_app(*, load_pipeline: bool = True, settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    logging.basicConfig(level=settings.log_level.upper())

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        if settings.metrics_port:
            metrics.serve(settings.metrics_port)
        if load_pipeline and getattr(app.state, "pipeline", None) is None:
            threading.Thread(target=_load_pipeline, args=(app, settings), daemon=True).start()
        yield

    app = FastAPI(title="labor-law-rag", version="0.1.0", lifespan=lifespan)
    app.state.pipeline = None
    app.state.startup_error = None
    app.state.budget = None
    app.state.runtime = Runtime(settings)
    app.state.demo_video_url = settings.demo_video_url or None
    app.state.law_meta = load_metadata(settings.law_raw_dir)
    app.state.articles = PgArticleStore(get_engine())  # connects on first use
    app.state.feedback = PgFeedbackStore(get_engine())
    errors.install(app)
    app.add_middleware(BodySizeLimit, max_bytes=settings.max_body_bytes)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.add_middleware(metrics.HttpMetrics)  # last added = outermost
    app.include_router(health_router)
    app.include_router(ask_router)
    app.include_router(law_router)
    app.include_router(feedback_router)
    return app


app = create_app()
