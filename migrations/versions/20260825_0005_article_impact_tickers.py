"""Per-ticker impact rows so confidence/reasoning become queryable per emiten.

Revision ID: 20260825_0005
Revises: 20260825_0004
Create Date: 2026-08-25
"""

from collections.abc import Sequence

from alembic import op

revision: str = "20260825_0005"
down_revision: str | None = "20260825_0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE IF NOT EXISTS article_impact_tickers (
            id bigserial PRIMARY KEY,
            article_id bigint NOT NULL REFERENCES news_articles(id) ON DELETE CASCADE,
            analysis_id bigint NOT NULL REFERENCES article_impact_analysis(id) ON DELETE CASCADE,
            ticker text NOT NULL,
            impact_type text NOT NULL DEFAULT 'neutral'
                CHECK (impact_type IN ('positive', 'negative', 'neutral')),
            confidence numeric NOT NULL DEFAULT 0,
            reasoning text NOT NULL DEFAULT '',
            source text NOT NULL DEFAULT 'ai'
                CHECK (source IN ('ai', 'peer')),
            created_at timestamptz NOT NULL DEFAULT now(),
            UNIQUE (analysis_id, ticker)
        )
        """
    )
    op.execute(
        "CREATE INDEX IF NOT EXISTS idx_article_impact_tickers_ticker ON article_impact_tickers (ticker)"
    )


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS article_impact_tickers")
