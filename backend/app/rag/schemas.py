"""Request/response models of /ask."""

from __future__ import annotations

import datetime as dt
import uuid
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, StringConstraints
from pydantic_core import PydanticCustomError

RefusalReason = Literal[
    "version_unavailable",  # as_of needs a text version the store does not have
    "insufficient_evidence",  # the LLM found the context insufficient
    "no_valid_citation",  # the LLM answered but cited nothing that was in the context
    "no_context",  # every retrieved chunk was dropped by the version rules
    "llm_refusal",  # the model's safety layer declined
    "output_filtered",  # nothing was left of the answer after the output filter
    "not_specified",  # the answer check kept no idea that answers the question (G3)
]


MAX_QUESTION_CHARS = 500


def _has_words(q: str) -> str:
    # "???", zero-width characters: nothing to look up.
    if not any(c.isalnum() for c in q):
        raise PydanticCustomError("question_empty", "question has no letters or digits")
    return q


Question = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=MAX_QUESTION_CHARS),
    AfterValidator(_has_words),
]


class AskRequest(BaseModel):
    question: Question
    # Date the law should be applied at; default: today in Vietnam (UTC+7).
    as_of: dt.date | None = None


class Citation(BaseModel):
    chunk_id: str
    citation: str  # "Khoản 1 Điều 139"
    article: int
    clause: str | None
    article_title: str
    intro: str  # câu dẫn of the Điều ("" if none)
    content: str
    text_effective_from: dt.date
    change_type: Literal["added", "amended"] | None
    amended_by: list[str]  # "khoản 1 Điều 29 của Luật Dân số số 113/2025/QH15"
    source_page: str


class RetrievedHit(BaseModel):
    rank: int
    chunk_id: str
    score: float
    status: Literal["kept", "dropped_added", "dropped_amended", "refused_amended"]
    text_effective_from: dt.date
    change_type: Literal["added", "amended"] | None


class Latency(BaseModel):
    embed_ms: float = 0.0
    retrieve_ms: float = 0.0
    filter_ms: float = 0.0  # version rules + context building
    llm_ms: float = 0.0  # model calls only; batch-run pacing waits are excluded
    verify_ms: float = 0.0  # answer check call (G3), pacing excluded; 0 when off
    pacing_wait_ms: float = 0.0  # smoke/eval client-side pacing (always 0 on /ask)
    total_ms: float = 0.0  # wall clock, pacing included


class LLMUsage(BaseModel):
    model: str  # model id reported by the API
    input_tokens: int
    output_tokens: int
    cached: bool = False  # from the smoke/eval LLM cache; /ask reports `from_cache` instead


class AskResponse(BaseModel):
    question: str
    as_of: dt.date
    answer: str
    refused: bool
    refusal_reason: RefusalReason | None = None
    citations: list[Citation] = []
    # Ids the LLM cited that were not in its context (removed from `citations`).
    rejected_citations: list[str] = []
    warnings: list[str] = []
    # Sentences the output filter took out of the answer (contact details not in the law).
    removed_sentences: int = 0
    # On a refusal for lack of grounds: the best-ranked clauses the LLM was given. They
    # are what was found, not grounds for an answer.
    nearest: list[Citation] = []
    retrieval: list[RetrievedHit] = []
    latency_ms: Latency
    llm_usage: LLMUsage | None = None
    verify_usage: LLMUsage | None = None  # answer check call (G3)
    verification: dict | None = None  # ideas of the draft and what was kept (G3)
    # Set by the API only (app/api/ask.py).
    answer_id: uuid.UUID | None = None  # new for every response; names it in /feedback
    config_version: str | None = None  # hash of everything that decides an answer
    from_cache: bool = False  # an earlier answer to the same question, date and config
    cached_at: dt.datetime | None = None


class LLMAnswer(BaseModel):
    """What the LLM must return (validated against prompt.ANSWER_SCHEMA)."""

    answer: str
    citations: list[str]
    refused: bool
