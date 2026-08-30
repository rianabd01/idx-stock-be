import secrets
from datetime import datetime, timedelta, timezone
from typing import Any, Optional
from psycopg import Connection
from psycopg.rows import dict_row


def ensure_session_tables(conn: Connection) -> None:
    with conn.cursor() as cur:
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS user_sessions (
                id BIGSERIAL PRIMARY KEY,
                user_id BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                session_token VARCHAR(255) NOT NULL UNIQUE,
                user_agent TEXT,
                ip_address VARCHAR(45),
                created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                expires_at TIMESTAMPTZ NOT NULL,
                is_revoked BOOLEAN NOT NULL DEFAULT FALSE
            );

            CREATE INDEX IF NOT EXISTS idx_user_sessions_token ON user_sessions(session_token);
            CREATE INDEX IF NOT EXISTS idx_user_sessions_user_id ON user_sessions(user_id);
            CREATE INDEX IF NOT EXISTS idx_user_sessions_active ON user_sessions(session_token, is_revoked, expires_at);
            """
        )
        conn.commit()


def create_user_session(
    conn: Connection,
    user_id: int,
    user_agent: Optional[str] = None,
    ip_address: Optional[str] = None,
    expire_days: int = 7,
) -> str:
    ensure_session_tables(conn)
    # Generate a cryptographically secure 64-character URL-safe random string
    session_token = secrets.token_urlsafe(48)
    expires_at = datetime.now(timezone.utc) + timedelta(days=expire_days)

    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO user_sessions (user_id, session_token, user_agent, ip_address, expires_at)
            VALUES (%s, %s, %s, %s, %s)
            RETURNING session_token;
            """,
            (user_id, session_token, user_agent, ip_address, expires_at),
        )
        conn.commit()

    return session_token


def get_active_session_user(conn: Connection, session_token: str) -> Optional[dict[str, Any]]:
    ensure_session_tables(conn)
    if not session_token:
        return None

    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            """
            SELECT 
                s.id as session_id,
                s.user_id,
                s.session_token,
                s.expires_at,
                s.is_revoked,
                u.email,
                u.name,
                u.avatar_url,
                u.auth_provider,
                u.password_hash
            FROM user_sessions s
            JOIN users u ON u.id = s.user_id
            WHERE s.session_token = %s
              AND s.is_revoked = FALSE
              AND s.expires_at > NOW();
            """,
            (session_token,),
        )
        row = cur.fetchone()
        return dict(row) if row else None


def revoke_user_session(conn: Connection, session_token: str) -> bool:
    ensure_session_tables(conn)
    if not session_token:
        return False

    with conn.cursor() as cur:
        cur.execute(
            """
            UPDATE user_sessions
            SET is_revoked = TRUE
            WHERE session_token = %s AND is_revoked = FALSE;
            """,
            (session_token,),
        )
        conn.commit()
        return cur.rowcount > 0


def revoke_all_sessions_for_user(
    conn: Connection,
    user_id: int,
    except_token: Optional[str] = None,
) -> int:
    ensure_session_tables(conn)
    with conn.cursor() as cur:
        if except_token:
            cur.execute(
                """
                UPDATE user_sessions
                SET is_revoked = TRUE
                WHERE user_id = %s AND session_token != %s AND is_revoked = FALSE;
                """,
                (user_id, except_token),
            )
        else:
            cur.execute(
                """
                UPDATE user_sessions
                SET is_revoked = TRUE
                WHERE user_id = %s AND is_revoked = FALSE;
                """,
                (user_id,),
            )
        conn.commit()
        return cur.rowcount
