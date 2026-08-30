"""Backend-owned vault index for company profiles.

Revision ID: 20260825_0001
Revises: 20260823_0004
Create Date: 2026-08-25
"""

from collections.abc import Sequence

from alembic import op

revision: str = "20260825_0001"
down_revision: str | None = "20260823_0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

def upgrade() -> None:
    statements = [
        """
        CREATE TABLE IF NOT EXISTS company_profiles (
            id bigserial PRIMARY KEY,
            ticker text NOT NULL UNIQUE,
            company_name text NOT NULL,
            sector text,
            subsector text,
            commodities text[] NOT NULL DEFAULT '{}',
            tags text[] NOT NULL DEFAULT '{}',
            compact_profile text NOT NULL DEFAULT '',
            full_profile text NOT NULL DEFAULT '',
            source_path text NOT NULL,
            profile_hash text NOT NULL,
            profile_version integer NOT NULL DEFAULT 1,
            indexed_at timestamptz NOT NULL DEFAULT now(),
            created_at timestamptz NOT NULL DEFAULT now(),
            updated_at timestamptz NOT NULL DEFAULT now()
        )
        """,
        "CREATE INDEX IF NOT EXISTS idx_company_profiles_sector ON company_profiles (sector)",
    ]
    for statement in statements:
        op.execute(statement)

def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS company_profiles")
