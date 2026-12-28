"""Reading the law without the LLM: GET /articles/{number} and GET /meta."""

from __future__ import annotations

import datetime as dt
from typing import Literal

from fastapi import APIRouter, Request
from pydantic import BaseModel

from app.api.errors import ApiError
from app.api.limits import client_key
from app.law.metadata import LawMetadata
from app.rag.schemas import MAX_QUESTION_CHARS

router = APIRouter(tags=["law"])


class LawSource(BaseModel):
    title: str
    document_number: str  # "45/2019/QH14"
    consolidated_number: str  # "18/VBHN-VPQH"
    consolidated_date: dt.date
    effective_from: dt.date
    coverage_until: dt.date  # the text is known to be complete up to this date
    not_included: list[str]  # amending laws that are not in the text
    source_page: str  # official page


class ArticleClause(BaseModel):
    chunk_id: str
    citation: str
    clause: str | None  # None: the Điều has no Khoản and `content` is its whole body
    content: str
    text_effective_from: dt.date
    change_type: Literal["added", "amended"] | None
    amended_by: list[str]


class Article(BaseModel):
    article: int
    heading: str
    article_title: str
    chapter: str
    chapter_title: str
    intro: str
    clauses: list[ArticleClause]
    source: LawSource


class Meta(BaseModel):
    source: LawSource
    max_question_chars: int
    demo_video_url: str | None  # for the screen shown when the daily budget is used up


def law_source(m: LawMetadata) -> LawSource:
    return LawSource(
        title=m.title,
        document_number=m.document_number,
        consolidated_number=m.consolidated_number,
        consolidated_date=m.consolidated_date,
        effective_from=m.default_effective_from,
        coverage_until=m.coverage_until,
        not_included=list(m.not_included),
        source_page=m.source_page,
    )


@router.get("/meta")
def meta(request: Request) -> Meta:
    state = request.app.state
    return Meta(
        source=law_source(state.law_meta),
        max_question_chars=MAX_QUESTION_CHARS,
        demo_video_url=state.demo_video_url,
    )


@router.get("/articles/{number}")
def article(number: int, request: Request) -> Article:
    state = request.app.state
    state.runtime.read_limiter.check(client_key(request, state.runtime.trusted_proxies))
    # Out-of-range numbers never reach the database (its column is a 32-bit integer).
    chunks = state.articles.get(number) if 0 < number < 1000 else []
    if not chunks:
        raise ApiError("ARTICLE_NOT_FOUND")
    first = chunks[0]
    return Article(
        article=first.article,
        heading=first.heading,
        article_title=first.article_title,
        chapter=first.chapter,
        chapter_title=first.chapter_title,
        intro=first.intro,
        clauses=[
            ArticleClause(
                chunk_id=c.chunk_id,
                citation=c.citation,
                clause=c.clause,
                content=c.content,
                text_effective_from=c.text_effective_from,
                change_type=c.change_type,
                amended_by=list(c.amended_by),
            )
            for c in chunks
        ],
        source=law_source(state.law_meta),
    )
