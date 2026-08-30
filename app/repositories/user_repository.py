from typing import Any, Optional
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError
from psycopg import Connection

ph = PasswordHasher()
PROTECTED_EMAILS = {"demo@email.com"}


def hash_password(password: str) -> str:
    """Hash password strictly using Argon2id."""
    return ph.hash(password)


def verify_password(password: str, stored_hash: Optional[str]) -> bool:
    """Verify password strictly using Argon2id without any fallback."""
    if not stored_hash:
        return False
    try:
        return ph.verify(stored_hash, password)
    except (VerifyMismatchError, InvalidHashError):
        return False


def get_user_by_email(conn: Connection, email: str) -> Optional[dict[str, Any]]:
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT id, email, password_hash, name, avatar_url, auth_provider, google_id, created_at, updated_at
            FROM users
            WHERE lower(email) = lower(%s)
            LIMIT 1
            """,
            (email.strip(),),
        )
        row = cur.fetchone()
        return dict(row) if row else None


def upsert_google_user(
    conn: Connection,
    email: str,
    name: str,
    avatar_url: Optional[str],
    google_id: Optional[str],
) -> dict[str, Any]:
    email = email.strip().lower()
    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO users (email, name, avatar_url, auth_provider, google_id, updated_at)
            VALUES (%s, %s, %s, 'google', %s, now())
            ON CONFLICT (email) DO UPDATE
            SET name = EXCLUDED.name,
                avatar_url = COALESCE(EXCLUDED.avatar_url, users.avatar_url),
                google_id = COALESCE(EXCLUDED.google_id, users.google_id),
                updated_at = now()
            RETURNING id, email, password_hash, name, avatar_url, auth_provider, google_id, created_at, updated_at
            """,
            (email, name, avatar_url, google_id),
        )
        row = cur.fetchone()
        conn.commit()
        return dict(row)


def set_user_password(
    conn: Connection,
    email: str,
    password: str,
    name: Optional[str] = None,
    allow_protected: bool = False,
) -> dict[str, Any]:
    email = email.strip().lower()
    if email in PROTECTED_EMAILS and not allow_protected:
        raise ValueError(f"Akun {email} dilindungi dan tidak dapat diubah kata sandinya.")

    hashed = hash_password(password)
    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO users (email, password_hash, name, auth_provider, updated_at)
            VALUES (%s, %s, %s, 'email', now())
            ON CONFLICT (email) DO UPDATE
            SET password_hash = EXCLUDED.password_hash,
                updated_at = now()
            RETURNING id, email, password_hash, name, avatar_url, auth_provider, google_id, created_at, updated_at
            """,
            (email, hashed, name or email.split("@")[0].title()),
        )
        row = cur.fetchone()
        conn.commit()
        return dict(row)


def change_user_password(
    conn: Connection,
    email: str,
    current_password: str,
    new_password: str,
) -> dict[str, Any]:
    email = email.strip().lower()
    if email in PROTECTED_EMAILS:
        raise ValueError(f"Akun {email} dilindungi dan tidak dapat diubah kata sandinya.")

    user = get_user_by_email(conn, email)
    if not user:
        raise ValueError("Pengguna tidak ditemukan.")

    if not user.get("password_hash") or not verify_password(current_password, user["password_hash"]):
        raise ValueError("Password saat ini salah.")

    hashed = hash_password(new_password)
    with conn.cursor() as cur:
        cur.execute(
            """
            UPDATE users
            SET password_hash = %s,
                updated_at = now()
            WHERE lower(email) = lower(%s)
            RETURNING id, email, password_hash, name, avatar_url, auth_provider, google_id, created_at, updated_at
            """,
            (hashed, email),
        )
        row = cur.fetchone()
        conn.commit()
        return dict(row)


def ensure_demo_user(conn: Connection) -> None:
    demo_email = "demo@email.com"
    existing = get_user_by_email(conn, demo_email)
    if not existing or not str(existing.get("password_hash", "")).startswith("$argon2"):
        set_user_password(conn, demo_email, "Demo123#", name="Demo Investor", allow_protected=True)
