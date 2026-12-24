from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

router = APIRouter(tags=["health"])


@router.get("/health")
def health() -> dict[str, str]:
    """Liveness probe. Does not touch the database."""
    return {"status": "ok"}


@router.get("/ready")
def ready(request: Request) -> JSONResponse:
    """Readiness: providers loaded, and every searchable chunk has a vector of the
    configured embedding identity and no other (see retrieval.StoreStatus)."""
    state = request.app.state
    pipeline = getattr(state, "pipeline", None)
    if pipeline is None:
        error = getattr(state, "startup_error", None)
        body = {"status": "error" if error else "starting", "error": error}
        return JSONResponse(body, status_code=503)
    try:
        st = pipeline.retriever.status()
    except Exception as e:  # DB down
        return JSONResponse({"status": "error", "error": type(e).__name__}, status_code=503)
    body = {
        "status": "ready" if st.ok else "not_ready",
        "embedding": st.expected.key,
        "searchable_chunks": st.searchable,
        "matching_vectors": st.matching,
        "foreign_vectors": {k.key: v for k, v in st.foreign.items()},
        "error": st.problem(),
    }
    return JSONResponse(body, status_code=200 if st.ok else 503)
