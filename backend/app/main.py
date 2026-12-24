import logging
import threading
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.ask import router as ask_router
from app.api.health import router as health_router
from app.config import Settings, get_settings

log = logging.getLogger(__name__)


def _load_pipeline(app: FastAPI, settings: Settings) -> None:
    """Loads providers in the background so /health answers while the model loads."""
    from app.rag.service import build_pipeline

    try:
        app.state.pipeline = build_pipeline(settings)
        log.info("pipeline loaded (embedding=%s)", app.state.pipeline.embedder.identity.key)
    except Exception as e:
        # Message only: never log settings or secrets.
        app.state.startup_error = f"{type(e).__name__}: {e}"
        log.error("pipeline failed to load: %s", app.state.startup_error)


def create_app(*, load_pipeline: bool = True) -> FastAPI:
    settings = get_settings()
    logging.basicConfig(level=settings.log_level.upper())

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        if load_pipeline and getattr(app.state, "pipeline", None) is None:
            threading.Thread(target=_load_pipeline, args=(app, settings), daemon=True).start()
        yield

    app = FastAPI(title="labor-law-rag", version="0.1.0", lifespan=lifespan)
    app.state.pipeline = None
    app.state.startup_error = None
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(health_router)
    app.include_router(ask_router)
    return app


app = create_app()
