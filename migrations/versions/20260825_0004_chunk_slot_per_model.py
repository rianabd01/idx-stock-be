"""Include model_name in chunk uniqueness so different embedding models coexist.

Revision ID: 20260825_0004
Revises: 20260825_0003
Create Date: 2026-08-25
"""

from collections.abc import Sequence

from alembic import op

revision: str = "20260825_0004"
down_revision: str | None = "20260825_0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        """
        ALTER TABLE company_profile_chunks
            DROP CONSTRAINT IF EXISTS company_profile_chunks_ticker_profile_version_chunk_type_key
        """
    )
    op.execute(
        """
        ALTER TABLE company_profile_chunks
            ADD CONSTRAINT company_profile_chunks_unique_slot
            UNIQUE (ticker, profile_version, chunk_type, model_name)
        """
    )


def downgrade() -> None:
    op.execute(
        """
        ALTER TABLE company_profile_chunks
            DROP CONSTRAINT IF EXISTS company_profile_chunks_unique_slot
        """
    )
