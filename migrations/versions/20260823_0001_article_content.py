"""Add article content and content_confidence to news_articles.

Revision ID: 20260823_0001
Revises: 20260817_0002
Create Date: 2026-08-23
"""

from collections.abc import Sequence

from alembic import op

revision: str = "20260823_0001"
down_revision: str | None = "20260817_0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    statements = [
        """
        ALTER TABLE news_articles
            ADD COLUMN IF NOT EXISTS content text,
            ADD COLUMN IF NOT EXISTS content_confidence numeric NOT NULL DEFAULT 0
        """,
        # Backfill artikel existing: summary ada -> 0.5, kosong -> 0.
        """
        UPDATE news_articles
        SET content_confidence = CASE WHEN summary IS NOT NULL THEN 0.5 ELSE 0 END
        WHERE content IS NULL
        """,
        "CREATE INDEX IF NOT EXISTS news_articles_content_missing_idx ON news_articles (id) WHERE content IS NULL",
    ]
    for statement in statements:
        op.execute(statement)


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS news_articles_content_missing_idx")
    op.execute("ALTER TABLE news_articles DROP COLUMN IF EXISTS content_confidence, DROP COLUMN IF EXISTS content")
