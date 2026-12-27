"""The Postgres stores of the product API, on a real database.

Skipped unless TEST_DATABASE_URL names an EMPTY throwaway database with pgvector:

    docker compose exec db createdb -U laborlaw laborlaw_test
    TEST_DATABASE_URL=postgresql+psycopg://...@localhost:5432/laborlaw_test pytest tests/test_api_postgres.py
"""  # noqa: E501

from __future__ import annotations

import os
import threading
import uuid
from pathlib import Path

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.feedback import FeedbackRequest, FeedbackRow, PgFeedbackStore
from app.config import Settings, get_settings
from app.law.chunks import build_chunks
from app.law.loader import load_law
from app.rag.articles import PgArticleStore
from app.rag.guard import Budget, LLMBudgetExceededError, PgLedger
from app.rag.store import ChunkRow, row_fields

URL = os.environ.get("TEST_DATABASE_URL", "")
pytestmark = pytest.mark.skipif(not URL, reason="TEST_DATABASE_URL is not set")


@pytest.fixture(scope="module")
def engine():
    from alembic.config import Config

    from alembic import command

    assert URL.rsplit("/", 1)[-1].endswith("_test"), "refusing a database not named *_test"
    old = os.environ.get("DATABASE_URL")
    os.environ["DATABASE_URL"] = URL
    get_settings.cache_clear()
    try:
        root = Path(__file__).resolve().parents[1]
        cfg = Config(str(root / "alembic.ini"))
        cfg.set_main_option("script_location", str(root / "alembic"))
        command.upgrade(cfg, "head")
        command.downgrade(cfg, "0003")
        command.upgrade(cfg, "head")
    finally:
        os.environ.pop("DATABASE_URL")
        if old is not None:
            os.environ["DATABASE_URL"] = old
        get_settings.cache_clear()
    e = create_engine(URL)
    with e.begin() as c:
        c.execute(text("TRUNCATE chunks, feedback, llm_usage_hourly"))
    yield e
    e.dispose()


def test_concurrent_reservations_do_not_overspend(engine) -> None:
    budget = Budget(PgLedger(engine), max_tokens=1000, max_requests=100)
    ok = []

    def go():
        try:
            budget.reserve(300)
            ok.append(1)
        except LLMBudgetExceededError:
            pass

    threads = [threading.Thread(target=go) for _ in range(10)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert len(ok) == 3
    hour = budget.ledger.buckets()[-1].hour
    budget.ledger.adjust(hour, -200, 0)
    assert sum(b.tokens for b in PgLedger(engine).buckets()) == 700  # survives the process


def test_feedback_is_one_row_per_answer_and_consent_is_enforced(engine) -> None:
    store = PgFeedbackStore(engine)
    fid = uuid.uuid4()
    store.save(FeedbackRequest(answer_id=fid, helpful=True, question="bí mật"))
    with Session(engine) as s:
        row = s.get(FeedbackRow, fid)
        assert row.helpful and row.question is None
    store.save(
        FeedbackRequest(
            answer_id=fid, helpful=False, reason="wrong", consent=True, question="q", answer="a"
        )
    )
    with Session(engine) as s:
        row = s.get(FeedbackRow, fid)
        assert (row.helpful, row.reason, row.question, row.answer) == (False, "wrong", "q", "a")
    with pytest.raises(IntegrityError), engine.begin() as c:
        c.execute(
            text(
                "INSERT INTO feedback (answer_id, helpful, refused, consent, question)"
                " VALUES (gen_random_uuid(), true, false, false, 'q')"
            )
        )


def test_article_is_read_whole_and_in_order(engine) -> None:
    loaded = load_law(Settings().law_raw_dir)
    chunks = [c for c in build_chunks(loaded.law, loaded.meta) if c.article in (25, 154)]
    with Session(engine) as s, s.begin():
        s.add_all(ChunkRow(**row_fields(c), row_hash="x") for c in reversed(chunks))
    store = PgArticleStore(engine)
    assert store.get(154) == [c for c in chunks if c.article == 154]
    assert store.get(9) == []
