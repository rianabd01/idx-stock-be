"""Drop feed_url and base_url from news_sources; pipeline is sitemap-only.

Revision ID: 20260823_0004
Revises: 20260823_0003
Create Date: 2026-08-23
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20260823_0004"
down_revision: str | None = "20260823_0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.drop_column("news_sources", "feed_url")
    op.drop_column("news_sources", "base_url")


def downgrade() -> None:
    op.add_column("news_sources", sa.Column("base_url", sa.Text(), nullable=False, server_default=""))
    # UNIQUE constraint is not restored; legacy RSS path is gone anyway.
    op.add_column("news_sources", sa.Column("feed_url", sa.Text(), nullable=False, server_default=""))
