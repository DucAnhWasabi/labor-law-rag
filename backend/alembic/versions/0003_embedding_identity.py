"""Store embedding provider, model and revision with every vector.

Replaces the single embedding_key column. Existing vectors have no recorded identity
and are cleared, so the next ingestion re-embeds them.

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-24
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0003"
down_revision: str | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("chunks", sa.Column("embedding_provider", sa.String(32), nullable=True))
    op.add_column("chunks", sa.Column("embedding_model", sa.Text, nullable=True))
    op.add_column("chunks", sa.Column("embedding_revision", sa.String(64), nullable=True))
    op.execute("UPDATE chunks SET embedding = NULL, embed_text_hash = NULL")
    op.drop_column("chunks", "embedding_key")
    op.create_check_constraint(
        "ck_embedding_identity",
        "chunks",
        "(embedding IS NULL) = (embedding_provider IS NULL)"
        " AND (embedding IS NULL) = (embedding_model IS NULL)"
        " AND (embedding IS NULL) = (embedding_revision IS NULL)",
    )


def downgrade() -> None:
    op.drop_constraint("ck_embedding_identity", "chunks", type_="check")
    op.add_column("chunks", sa.Column("embedding_key", sa.Text, nullable=True))
    op.execute("UPDATE chunks SET embedding = NULL, embed_text_hash = NULL")
    op.drop_column("chunks", "embedding_revision")
    op.drop_column("chunks", "embedding_model")
    op.drop_column("chunks", "embedding_provider")
