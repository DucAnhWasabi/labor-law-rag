"""Chunks table with pgvector embeddings.

No ANN index: 676 rows, exact cosine search (see ADR 0006).

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-24
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from pgvector.sqlalchemy import Vector
from sqlalchemy.dialects.postgresql import JSONB

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "chunks",
        sa.Column("chunk_id", sa.String(32), primary_key=True),
        sa.Column("ordinal", sa.Integer, nullable=False),
        sa.Column("chapter", sa.String(16), nullable=False),
        sa.Column("chapter_title", sa.Text, nullable=False),
        sa.Column("section", sa.Integer, nullable=True),
        sa.Column("article", sa.Integer, nullable=False),
        sa.Column("article_title", sa.Text, nullable=False),
        sa.Column("heading", sa.Text, nullable=False),
        sa.Column("intro", sa.Text, nullable=False),
        sa.Column("clause", sa.String(8), nullable=True),
        sa.Column("content", sa.Text, nullable=False),
        sa.Column("embed_text", sa.Text, nullable=False),
        sa.Column("document_number", sa.String(32), nullable=False),
        sa.Column("consolidated_number", sa.String(32), nullable=False),
        sa.Column("text_effective_from", sa.Date, nullable=False),
        sa.Column("change_type", sa.String(16), nullable=True),
        sa.Column("amended_points", JSONB, nullable=False),
        sa.Column("amended_by", JSONB, nullable=False),
        sa.Column("searchable", sa.Boolean, nullable=False),
        sa.Column("source_page", sa.Text, nullable=False),
        sa.Column("row_hash", sa.String(64), nullable=False),
        sa.Column("embedding_key", sa.Text, nullable=True),
        sa.Column("embed_text_hash", sa.String(64), nullable=True),
        sa.Column("embedding", Vector(1024), nullable=True),
        sa.CheckConstraint(
            "change_type IS NULL OR change_type IN ('added', 'amended')", name="ck_change_type"
        ),
    )
    op.create_index("ix_chunks_article", "chunks", ["article"])


def downgrade() -> None:
    op.drop_index("ix_chunks_article", table_name="chunks")
    op.drop_table("chunks")
