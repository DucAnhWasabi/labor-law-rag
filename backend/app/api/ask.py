from __future__ import annotations

import uuid

from fastapi import APIRouter, Request

from app import metrics
from app.api.errors import ApiError
from app.api.limits import client_key
from app.api.runtime import AnswerCache, Runtime, config_version, neutralize_tags
from app.rag.pipeline import AskPipeline, today_vn
from app.rag.schemas import AskRequest, AskResponse

router = APIRouter(tags=["ask"])


def _pipeline(request: Request) -> AskPipeline:
    pipeline = getattr(request.app.state, "pipeline", None)
    if pipeline is None:
        raise ApiError("STARTING", retry_after=30)
    return pipeline


@router.post("/ask")
async def ask(body: AskRequest, request: Request) -> AskResponse:
    """One question, one answer (ADR 0018). The event loop only does bookkeeping here;
    embedding, search and the LLM call run in a bounded pool of worker threads."""
    rt: Runtime = request.app.state.runtime
    rt.ask_limiter.check(client_key(request, rt.trusted_proxies))
    pipeline = _pipeline(request)
    budget = request.app.state.budget
    question = neutralize_tags(body.question)
    as_of = body.as_of or today_vn()
    version = config_version(pipeline)
    key = AnswerCache.key(question, as_of, version)

    def work() -> AskResponse:
        if budget is not None:
            budget.check()  # say so before spending time on the embedding
        answered = pipeline.ask(question, as_of)
        # Also after a timeout: the user's next try is then served from the cache.
        rt.cache.put(key, answered)
        return answered

    cached = rt.cache.get(key)
    resp = cached or await rt.run(work)
    metrics.record_answer(resp, cached=cached is not None)
    return resp.model_copy(
        update={
            "question": body.question,
            "answer_id": uuid.uuid4(),
            "config_version": version,
        }
    )
