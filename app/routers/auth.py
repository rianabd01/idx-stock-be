from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel

from app.core.db import get_connection
from app.core.security import require_authenticated_user, verify_google_oauth_token
from app.repositories.session_repository import (
    create_user_session,
    revoke_all_sessions_for_user,
    revoke_user_session,
)
from app.repositories.user_repository import (
    PROTECTED_EMAILS,
    change_user_password,
    ensure_demo_user,
    get_user_by_email,
    set_user_password,
    upsert_google_user,
    verify_password,
)

router = APIRouter(prefix="/auth", tags=["auth"])

COOKIE_MAX_AGE_SECONDS = 7 * 24 * 3600  # 7 days


def is_https_request(request: Request) -> bool:
    forwarded_proto = request.headers.get("x-forwarded-proto", "")
    if forwarded_proto:
        return forwarded_proto.split(",")[0].strip().lower() == "https"
    return request.url.scheme == "https"


def cookie_security_params(request: Request) -> dict[str, object]:
    if is_https_request(request):
        return {"samesite": "none", "secure": True}
    return {"samesite": "lax", "secure": False}


def extract_session_token(request: Request) -> str | None:
    session_token = request.cookies.get("session_id") or request.cookies.get(
        "access_token"
    )
    if session_token:
        return session_token
    auth_header = request.headers.get("authorization", "")
    if auth_header.startswith("Bearer "):
        return auth_header.replace("Bearer ", "", 1).strip() or None
    return None


def set_auth_cookies(response: Response, session_token: str, request: Request) -> None:
    security_params = cookie_security_params(request)


def is_https_request(request: Request) -> bool:
    forwarded_proto = request.headers.get("x-forwarded-proto", "")
    if forwarded_proto:
        return forwarded_proto.split(",")[0].strip().lower() == "https"
    return request.url.scheme == "https" or request.scope.get("scheme") == "https"


def cookie_security_params(request: Request) -> dict[str, object]:
    if is_https_request(request):
        return {"samesite": "none", "secure": True}
    return {"samesite": "lax", "secure": False}


def extract_session_token(request: Request) -> str | None:
    session_token = request.cookies.get("session_id") or request.cookies.get(
        "access_token"
    )
    if session_token:
        return session_token
    auth_header = request.headers.get("authorization", "")
    if auth_header.startswith("Bearer "):
        return auth_header.replace("Bearer ", "", 1).strip() or None
    return None


def set_auth_cookies(response: Response, session_token: str, request: Request) -> None:
    security_params = cookie_security_params(request)
    # Set session_id cookie
    response.set_cookie(
        key="session_id",
        value=session_token,
        max_age=COOKIE_MAX_AGE_SECONDS,
        httponly=True,
        path="/",
        **security_params,
    )
    # Also set access_token cookie for fallback
    response.set_cookie(
        key="access_token",
        value=session_token,
        max_age=COOKIE_MAX_AGE_SECONDS,
        httponly=True,
        path="/",
        **security_params,
    )


def clear_auth_cookies(response: Response, request: Request) -> None:
    security_params = cookie_security_params(request)
    response.delete_cookie(key="session_id", httponly=True, path="/", **security_params)
    response.delete_cookie(
        key="access_token", httponly=True, path="/", **security_params
    )


class GoogleAuthRequest(BaseModel):
    token: str


class EmailPasswordLoginRequest(BaseModel):
    email: str
    password: str


class SetPasswordRequest(BaseModel):
    email: str
    password: str


class ChangePasswordRequest(BaseModel):
    email: str
    current_password: str
    new_password: str


@router.get("/me")
def get_current_user_profile(user_payload: dict = Depends(require_authenticated_user)):
    return {
        "ok": True,
        "user": {
            "id": str(user_payload["sub"]),
            "name": user_payload.get("name") or user_payload["email"].split("@")[0],
            "email": user_payload["email"],
            "avatar_url": user_payload.get("avatar_url"),
            "auth_provider": user_payload.get("auth_provider", "email"),
            "has_password": bool(user_payload.get("has_password", True)),
        },
        "token": user_payload.get("session_token"),
    }


@router.post("/logout")
def logout_user(request: Request, response: Response):
    session_token = extract_session_token(request)

    if session_token:
        try:
            with get_connection() as conn:
                revoke_user_session(conn, session_token)
        except Exception:
            pass

    clear_auth_cookies(response, request)
    return {"ok": True, "message": "Sesi berhasil dicabut dan logout berhasil."}


@router.post("/login")
def login_with_email_password(
    payload: EmailPasswordLoginRequest,
    request: Request,
    response: Response,
):
    email = payload.email.strip().lower()
    password = payload.password.strip()

    if not email or not password:
        raise HTTPException(status_code=400, detail="Email dan password wajib diisi.")

    with get_connection() as conn:
        ensure_demo_user(conn)
        user = get_user_by_email(conn, email)

        if not user or not user.get("password_hash"):
            raise HTTPException(status_code=401, detail="Email atau password salah.")

        if not verify_password(password, user["password_hash"]):
            raise HTTPException(status_code=401, detail="Email atau password salah.")

        # Create stateful session in PostgreSQL
        user_agent = request.headers.get("user-agent")
        client_ip = request.client.host if request.client else None
        session_token = create_user_session(conn, user["id"], user_agent, client_ip)

        set_auth_cookies(response, session_token, request)

        return {
            "ok": True,
            "user": {
                "id": str(user["id"]),
                "name": user["name"] or email.split("@")[0],
                "email": user["email"],
                "avatar_url": user["avatar_url"],
                "auth_provider": user["auth_provider"],
                "has_password": True,
            },
            "token": session_token,
        }


@router.post("/google")
def verify_google_token(
    payload: GoogleAuthRequest,
    request: Request,
    response: Response,
):
    token = payload.token.strip()
    if not token:
        raise HTTPException(status_code=400, detail="Token is required")

    google_data = verify_google_oauth_token(token)

    if not google_data or "email" not in google_data:
        raise HTTPException(status_code=401, detail="Google authentication failed")

    email = google_data.get("email", "").lower()
    name = google_data.get("name") or email.split("@")[0]
    avatar_url = google_data.get("picture")
    google_id = google_data.get("sub")

    with get_connection() as conn:
        user = upsert_google_user(conn, email, name, avatar_url, google_id)

        # Create stateful session in PostgreSQL
        user_agent = request.headers.get("user-agent")
        client_ip = request.client.host if request.client else None
        session_token = create_user_session(conn, user["id"], user_agent, client_ip)

        set_auth_cookies(response, session_token, request)

        return {
            "ok": True,
            "user": {
                "id": str(user["id"]),
                "name": user["name"],
                "email": user["email"],
                "avatar_url": user["avatar_url"],
                "auth_provider": user["auth_provider"],
                "has_password": bool(user.get("password_hash")),
            },
            "token": session_token,
        }


@router.post("/set-password")
def set_initial_password(payload: SetPasswordRequest):
    email = payload.email.strip().lower()
    password = payload.password.strip()

    # Backend Level Protection for demo account
    if email in PROTECTED_EMAILS:
        raise HTTPException(
            status_code=403,
            detail="Anda tidak dapat mengubah kata sandi akun ini.",
        )

    if not email or len(password) < 6:
        raise HTTPException(
            status_code=400,
            detail="Password minimal harus 6 karakter.",
        )

    with get_connection() as conn:
        user = get_user_by_email(conn, email)
        if user and user.get("password_hash"):
            raise HTTPException(
                status_code=400,
                detail="Akun ini sudah memiliki kata sandi. Gunakan fitur Ganti Kata Sandi.",
            )

        try:
            updated_user = set_user_password(conn, email, password)
            return {
                "ok": True,
                "message": "Kata sandi berhasil diatur.",
                "email": updated_user["email"],
            }
        except ValueError as err:
            raise HTTPException(status_code=403, detail=str(err))


@router.post("/change-password")
def update_user_password(payload: ChangePasswordRequest, request: Request):
    email = payload.email.strip().lower()
    current_pwd = payload.current_password.strip()
    new_pwd = payload.new_password.strip()

    # Backend Level Protection for demo account
    if email in PROTECTED_EMAILS:
        raise HTTPException(
            status_code=403,
            detail="Anda tidak dapat mengubah kata sandi akun ini.",
        )

    if not email or not current_pwd:
        raise HTTPException(status_code=400, detail="Password saat ini wajib diisi.")

    if len(new_pwd) < 6:
        raise HTTPException(status_code=400, detail="Password baru minimal 6 karakter.")

    with get_connection() as conn:
        try:
            updated_user = change_user_password(conn, email, current_pwd, new_pwd)
            # Revoke other sessions on password change for security
            current_token = extract_session_tokenextract_session_token(request)
            revoke_all_sessions_for_user(
                conn, updated_user["id"], except_token=current_token
            )

            return {
                "ok": True,
                "message": "Kata sandi berhasil diperbarui. Sesi di perangkat lain telah dinonaktifkan.",
                "email": updated_user["email"],
            }
        except ValueError as err:
            raise HTTPException(status_code=400, detail=str(err))
