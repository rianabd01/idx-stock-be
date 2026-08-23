"""Add sitemap XPath configuration columns to news_sources.

Revision ID: 20260823_0003
Revises: 20260823_0002
Create Date: 2026-08-23
"""

from collections.abc import Sequence

from alembic import op

revision: str = "20260823_0003"
down_revision: str | None = "20260823_0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    statements = [
        """
        ALTER TABLE news_sources
            ADD COLUMN IF NOT EXISTS item_xpath text,
            ADD COLUMN IF NOT EXISTS url_xpath text,
            ADD COLUMN IF NOT EXISTS title_xpath text,
            ADD COLUMN IF NOT EXISTS publication_date_xpath text
        """,
    ]
    for statement in statements:
        op.execute(statement)


def downgrade() -> None:
    op.execute(
        """
        ALTER TABLE news_sources
            DROP COLUMN IF EXISTS publication_date_xpath,
            DROP COLUMN IF EXISTS title_xpath,
            DROP COLUMN IF EXISTS url_xpath,
            DROP COLUMN IF EXISTS item_xpath
        """
    )
