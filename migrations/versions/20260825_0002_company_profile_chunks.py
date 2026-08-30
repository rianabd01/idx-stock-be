"""Company profile chunks for vector retrieval (Phase 5).

Embedding disimpan sebagai float8[] native Postgres (pgvector belum tersedia
di server); retrieval dihitung in-process via cosine similarity.
Kolom model_name menjaga kompatibilitas vector space antar embedding model.

Revision ID: 20260825_0002
Revises: 20260825_0001
Create Date: 2026-08-25
"""

from collections.abc import Sequence

from alembic import op

revision: str = "20260825_0002"
down_revision: str | None = "20260825_0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    statements = [
        """
        CREATE TABLE IF NOT EXISTS company_profile_chunks (
            id bigserial PRIMARY KEY,
            ticker text NOT NULL REFERENCES company_profiles(ticker) ON DELETE CASCADE,
            profile_version integer NOT NULL,
            chunk_type text NOT NULL CHECK (
                chunk_type IN ('overview', 'revenue', 'driver', 'risk', 'commodity', 'sensitivity')
            ),
            content text NOT NULL,
            embedding double precision[] NOT NULL,
            content_hash text NOT NULL,
            embedded_at timestamptz NOT NULL DEFAULT now(),
            created_at timestamptz NOT NULL DEFAULT now(),
            UNIQUE (ticker, profile_version, chunk_type)
        )
        """,
        "CREATE INDEX IF NOT EXISTS idx_company_profile_chunks_ticker ON company_profile_chunks (ticker)",
    ]
    for statement in statements:
        op.execute(statement)


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS company_profile_chunks")
