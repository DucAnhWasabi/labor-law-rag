"""LLM usage per hour (daily budget of /ask) and user feedback.

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-28
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0004"
down_revision: str | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "llm_usage_hourly",
        sa.Column("hour", sa.DateTime(timezone=True), primary_key=True),
        sa.Column("tokens", sa.BigInteger, nullable=False),
        sa.Column("requests", sa.Integer, nullable=False),
    )
    op.create_table(
        "feedback",
        sa.Column("answer_id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.Column("helpful", sa.Boolean, nullable=False),
        sa.Column("reason", sa.String(32), nullable=True),
        sa.Column("note", sa.Text, nullable=True),
        sa.Column("refused", sa.Boolean, nullable=False),
        sa.Column("config_version", sa.String(32), nullable=True),
        sa.Column("consent", sa.Boolean, nullable=False),
        sa.Column("question", sa.Text, nullable=True),
        sa.Column("answer", sa.Text, nullable=True),
        # The privacy rule also holds in the database.
        sa.CheckConstraint(
            "consent OR (question IS NULL AND answer IS NULL)", name="ck_feedback_consent"
        ),
    )


def downgrade() -> None:
    op.drop_table("feedback")
    op.drop_table("llm_usage_hourly")
