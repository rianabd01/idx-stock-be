"""Add target_selector and sitemap_url to news_sources.

Revision ID: 20260823_0002
Revises: 20260823_0001
Create Date: 2026-08-23
"""

from collections.abc import Sequence

from alembic import op

revision: str = "20260823_0002"
down_revision: str | None = "20260823_0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        """
        ALTER TABLE news_sources
            ADD COLUMN IF NOT EXISTS target_selector text,
            ADD COLUMN IF NOT EXISTS sitemap_url text
        """
    )


def downgrade() -> None:
    op.execute("ALTER TABLE news_sources DROP COLUMN IF EXISTS sitemap_url, DROP COLUMN IF EXISTS target_selector")
