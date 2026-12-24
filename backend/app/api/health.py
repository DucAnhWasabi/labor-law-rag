from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

router = APIRouter(tags=["health"])


@router.get("/health")
def health() -> dict[str, str]:
    """Liveness probe. Does not touch the database."""
    return {"status": "ok"}


@router.get("/ready")
def ready(request: Request) -> JSONResponse:
    """Readiness: providers loaded and the store holds chunks for the current embedding."""
    state = request.app.state
    pipeline = getattr(state, "pipeline", None)
    if pipeline is None:
        error = getattr(state, "startup_error", None)
        body = {"status": "error" if error else "starting", "error": error}
        return JSONResponse(body, status_code=503)
    try:
        n = pipeline.retriever.count()
    except Exception as e:  # DB down
        return JSONResponse({"status": "error", "error": type(e).__name__}, status_code=503)
    body = {"status": "ready" if n else "empty", "chunks": n, "embedding": pipeline.embedder.key}
    return JSONResponse(body, status_code=200 if n else 503)
