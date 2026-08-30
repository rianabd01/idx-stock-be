import json
import os
import urllib.request
import urllib.error
from datetime import datetime, timedelta, timezone
from typing import Any, Optional
import jwt
from fastapi import Header, HTTPException, Request
from psycopg import Connection

from app.core.db import get_connection
from app.repositories.session_repository import get_active_session_user

JWT_SECRET = os.environ.get("JWT_SECRET", "idx-stock-production-jwt-secret-key-2026-secure")
JWT_ALGORITHM = "HS256"
JWT_EXPIRE_DAYS = 7


def create_access_token(user_id: str | int, email: str, name: str) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user_id),
        "email": email.lower(),
        "name": name,
        "iat": now,
        "exp": now + timedelta(days=JWT_EXPIRE_DAYS),
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)


def verify_google_oauth_token(token: str) -> Optional[dict[str, Any]]:
    # 1. Verify as Google ID Token
    try:
        url = f"https://oauth2.googleapis.com/tokeninfo?id_token={token}"
        req = urllib.request.Request(url, headers={"User-Agent": "IDX-Stock-Backend/1.0"})
        with urllib.request.urlopen(req, timeout=5) as response:
            data = json.loads(response.read().decode("utf-8"))
            if "email" in data:
                return data
    except Exception:
        pass

    # 2. Verify as Google Access Token
    try:
        url = f"https://www.googleapis.com/oauth2/v3/userinfo?access_token={token}"
        req = urllib.request.Request(url, headers={"User-Agent": "IDX-Stock-Backend/1.0"})
        with urllib.request.urlopen(req, timeout=5) as response:
            data = json.loads(response.read().decode("utf-8"))
            if "email" in data:
                return data
    except Exception:
        pass

    return None


def require_authenticated_user(
    request: Request,
    authorization: Optional[str] = Header(None),
) -> dict[str, Any]:
    # 1. First priority: Check HttpOnly cookie (session_id or access_token)
    token = request.cookies.get("session_id") or request.cookies.get("access_token")

    # 2. Second priority: Check Authorization Bearer header
    if not token and authorization and authorization.startswith("Bearer "):
        token = authorization.replace("Bearer ", "").strip()

    if not token:
        raise HTTPException(
            status_code=401,
            detail="Akses memerlukan autentikasi login.",
        )

    # 3. Check Stateful Session in PostgreSQL Database
    try:
        with get_connection() as conn:
            session_user = get_active_session_user(conn, token)
            if session_user:
                return {
                    "sub": str(session_user["user_id"]),
                    "email": session_user["email"],
                    "name": session_user["name"] or session_user["email"].split("@")[0],
                    "avatar_url": session_user["avatar_url"],
                    "auth_provider": session_user["auth_provider"],
                    "has_password": bool(session_user.get("password_hash")),
                    "session_token": session_user["session_token"],
                }
    except Exception:
        pass

    # 4. Fallback A: Check signed JWT (for backwards compatibility)
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        return payload
    except jwt.PyJWTError:
        pass

    # 5. Fallback B: Check live Google OAuth token
    google_data = verify_google_oauth_token(token)
    if google_data and "email" in google_data:
        return {
            "sub": google_data.get("sub"),
            "email": google_data.get("email"),
            "name": google_data.get("name"),
        }

    # If neither valid DB session, JWT, nor Google token -> REJECT
    raise HTTPException(
        status_code=401,
        detail="Sesi autentikasi tidak valid atau sudah kedaluwarsa.",
    )
