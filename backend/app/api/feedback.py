"""POST /feedback: was the answer useful, why not, an optional note.

The question and the answer are stored only when the user ticks consent for this very
feedback. Without it they are dropped here even if a client sends them.
"""

from __future__ import annotations

import datetime as dt
import uuid
from typing import Annotated, Literal, Protocol

from fastapi import APIRouter, Request
from pydantic import AfterValidator, BaseModel, StringConstraints, model_validator
from sqlalchemy import Boolean, DateTime, Engine, String, Text, func
from sqlalchemy.dialects.postgresql import UUID, insert
from sqlalchemy.orm import Mapped, Session, mapped_column

from app.api.limits import client_key
from app.db import Base
from app.rag.schemas import MAX_QUESTION_CHARS

router = APIRouter(tags=["feedback"])

Reason = Literal[
    "wrong",  # sai nội dung
    "incomplete",  # thiếu điều kiện hoặc ngoại lệ
    "wrong_citation",  # trích dẫn không đúng
    "should_answer",  # từ chối dù Bộ luật có quy định
    "unclear",  # khó hiểu
    "other",
]


def _no_nul(v: str) -> str:
    return v.replace("\x00", "")  # PostgreSQL text cannot hold NUL


def _text(limit: int):
    return Annotated[
        str,
        StringConstraints(strip_whitespace=True, max_length=limit),
        AfterValidator(_no_nul),
    ]


class FeedbackRequest(BaseModel):
    answer_id: uuid.UUID
    helpful: bool
    reason: Reason | None = None
    note: _text(1000) | None = None  # type: ignore[valid-type]
    refused: bool = False
    config_version: _text(32) | None = None  # type: ignore[valid-type]
    consent: bool = False  # the user agrees to store the two texts below
    question: _text(MAX_QUESTION_CHARS) | None = None  # type: ignore[valid-type]
    answer: _text(20_000) | None = None  # type: ignore[valid-type]

    @model_validator(mode="after")
    def _rules(self) -> FeedbackRequest:
        if self.helpful:
            self.reason = None
        elif self.reason is None:
            raise ValueError("a reason is required when the answer was not helpful")
        if not self.consent:
            self.question = self.answer = None
        return self


class FeedbackStore(Protocol):
    def save(self, f: FeedbackRequest) -> None:
        """One row per answer_id: sending again replaces the earlier feedback."""
        ...


class FeedbackRow(Base):
    __tablename__ = "feedback"

    answer_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True)
    created_at: Mapped[dt.datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    helpful: Mapped[bool] = mapped_column(Boolean)
    reason: Mapped[str | None] = mapped_column(String(32))
    note: Mapped[str | None] = mapped_column(Text)
    refused: Mapped[bool] = mapped_column(Boolean)
    config_version: Mapped[str | None] = mapped_column(String(32))
    consent: Mapped[bool] = mapped_column(Boolean)
    question: Mapped[str | None] = mapped_column(Text)  # NULL unless consent
    answer: Mapped[str | None] = mapped_column(Text)  # NULL unless consent


class PgFeedbackStore:
    def __init__(self, engine: Engine) -> None:
        self.engine = engine

    def save(self, f: FeedbackRequest) -> None:
        values = {**f.model_dump(), "note": f.note or None}
        stmt = insert(FeedbackRow).values(**values)
        changes = {k: stmt.excluded[k] for k in values if k != "answer_id"}
        with Session(self.engine) as s, s.begin():
            s.execute(
                stmt.on_conflict_do_update(
                    index_elements=[FeedbackRow.answer_id],
                    set_={**changes, "created_at": func.now()},
                )
            )


class FeedbackSaved(BaseModel):
    status: Literal["saved"] = "saved"
    question_stored: bool


@router.post("/feedback")
def feedback(body: FeedbackRequest, request: Request) -> FeedbackSaved:
    state = request.app.state
    state.runtime.feedback_limiter.check(client_key(request, state.runtime.trusted_proxies))
    state.feedback.save(body)
    return FeedbackSaved(question_stored=body.question is not None)
