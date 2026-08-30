"""Create users table for persistent authentication and profile data.

Revision ID: 20260830_0001
Revises: 20260825_0005
Create Date: 2026-08-30
"""

from collections.abc import Sequence
from alembic import op

revision: str = "20260830_0001"
down_revision: str | None = "20260825_0005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE IF NOT EXISTS users (
            id bigserial PRIMARY KEY,
            email text NOT NULL UNIQUE,
            password_hash text,
            name text NOT NULL DEFAULT '',
            avatar_url text,
            auth_provider text NOT NULL DEFAULT 'email'
                CHECK (auth_provider IN ('email', 'google')),
            google_id text,
            created_at timestamptz NOT NULL DEFAULT now(),
            updated_at timestamptz NOT NULL DEFAULT now()
        );
        """
    )
    op.execute(
        "CREATE INDEX IF NOT EXISTS idx_users_email ON users (lower(email))"
    )
    op.execute(
        "CREATE INDEX IF NOT EXISTS idx_users_google_id ON users (google_id)"
    )


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS users")
