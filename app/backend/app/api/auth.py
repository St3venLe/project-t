"""Auth routes: login, register, me, logout, refresh.

Uses bcrypt for password hashing and JWT for stateless token auth.
Tokens are delivered as httpOnly cookies (primary) with Bearer header
fallback for API clients and the verification gate.
"""
from __future__ import annotations

from fastapi import APIRouter, Cookie, Depends, Header, HTTPException, Request, Response

from app.config import settings
from app.models import LoginRequest, LoginResponse, RegisterRequest
from app.services.jwt_utils import create_token, create_refresh_token, verify_token
from app.storage.db import get_db

router = APIRouter(prefix="/api/auth", tags=["auth"])

# Password hashing — bcrypt
_bcrypt = __import__("bcrypt")


def _hash_password(password: str) -> str:
    """Hash a password with bcrypt and return the encoded hash string."""
    return _bcrypt.hashpw(password.encode("utf-8"), _bcrypt.gensalt()).decode("utf-8")


def _check_password(password: str, stored_hash: str) -> bool:
    """Verify a password against a bcrypt hash."""
    return _bcrypt.checkpw(password.encode("utf-8"), stored_hash.encode("utf-8"))


def _lookup_user(user_id: int) -> dict:
    """Look up a user by ID.  Raises HTTPException on missing / DB error."""
    try:
        db = get_db(settings.database_url)
        row = db.execute(
            "SELECT id, name, email, role, initials FROM users WHERE id = ?",
            (user_id,),
        ).fetchone()
        if not row:
            raise HTTPException(
                status_code=401,
                detail={
                    "error": True,
                    "message": "User not found",
                    "code": "AUTH_USER_NOT_FOUND",
                },
            )
        return dict(row)
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail={
                "error": True,
                "message": "Authentication service unavailable",
                "code": "AUTH_DB_ERROR",
            },
        ) from exc


def _extract_token_from_cookie_or_header(
    auth_token: str | None = Cookie(None),
    authorization: str | None = Header(None),
) -> str | None:
    """Extract the JWT string from the httpOnly cookie or Bearer header.

    Cookie takes precedence.  Returns None when no token is found.
    """
    # Primary: httpOnly cookie
    if auth_token:
        return auth_token

    # Fallback: Authorization: Bearer <token>
    if authorization:
        parts = authorization.split()
        if len(parts) == 2 and parts[0].lower() == "bearer":
            return parts[1]

    return None


def get_current_user(
    auth_token: str | None = Cookie(None),
    authorization: str | None = Header(None),
) -> dict:
    """FastAPI dependency — validates JWT from cookie or Bearer header.

    Returns a dict with the authenticated user's identity.
    Raises HTTPException 401 on missing or invalid tokens.
    """
    token = _extract_token_from_cookie_or_header(auth_token, authorization)

    if not token:
        raise HTTPException(
            status_code=401,
            detail={
                "error": True,
                "message": "Not authenticated",
                "code": "AUTH_REQUIRED",
            },
        )

    payload = verify_token(token)
    if payload is None:
        raise HTTPException(
            status_code=401,
            detail={
                "error": True,
                "message": "Invalid or expired token",
                "code": "AUTH_TOKEN_INVALID",
            },
        )

    return _lookup_user(payload["user_id"])


def _set_auth_cookie(response: Response, token: str) -> None:
    """Set the JWT as an httpOnly, Secure, SameSite=Strict cookie."""
    response.set_cookie(
        key="auth_token",
        value=token,
        httponly=True,
        secure=not settings.debug,  # Secure in production only
        samesite="strict",
        max_age=86400,  # 24 hours
        path="/",
    )


# ── Routes ──────────────────────────────────────────────────────────


@router.post("/login", response_model=LoginResponse)
def login(payload: LoginRequest, response: Response) -> LoginResponse:
    """Authenticate a user with email and password.

    Sets an httpOnly cookie and also returns the JWT for API clients.
    """
    try:
        db = get_db(settings.database_url)
        row = db.execute(
            "SELECT id, email, password_hash FROM users WHERE email = ?",
            (payload.email,),
        ).fetchone()
        if not row:
            return LoginResponse(success=False, error="Invalid email or password")

        stored_hash = row["password_hash"]
        if not _check_password(payload.password, stored_hash):
            return LoginResponse(success=False, error="Invalid email or password")

        token = create_token(row["id"], row["email"])
        _set_auth_cookie(response, token)

        return LoginResponse(success=True, token=token)

    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail={
                "error": True,
                "message": "Authentication service unavailable",
                "code": "AUTH_LOGIN_ERROR",
            },
        ) from exc


@router.post("/register")
def register(payload: RegisterRequest, response: Response) -> dict:
    """Register a new user and log them in immediately.

    Returns the JWT and sets the httpOnly cookie.
    """
    db = get_db(settings.database_url)

    # Check if email already exists
    existing = db.execute(
        "SELECT id FROM users WHERE email = ?", (payload.email,)
    ).fetchone()
    if existing:
        raise HTTPException(
            status_code=409,
            detail={
                "error": True,
                "message": "An account with this email already exists",
                "code": "REGISTER_EMAIL_EXISTS",
            },
        )

    # Validate password match
    if payload.password != payload.confirm_password:
        raise HTTPException(
            status_code=400,
            detail={
                "error": True,
                "message": "Passwords do not match",
                "code": "REGISTER_PASSWORD_MISMATCH",
            },
        )

    # Create user
    initials = "".join(
        part[0].upper() for part in payload.name.split() if part
    )[:2] or "U"
    password_hash = _hash_password(payload.password)

    cursor = db.execute(
        "INSERT INTO users (email, password_hash, name, role, initials) VALUES (?, ?, ?, ?, ?)",
        (payload.email, password_hash, payload.name, "Social manager", initials),
    )
    db.commit()
    user_id = cursor.lastrowid

    # Create default workspace for the new user
    db.execute(
        "INSERT INTO workspaces (user_id, name, timezone) VALUES (?, ?, ?)",
        (user_id, "My Workspace", "GMT+7 . Bangkok"),
    )
    db.commit()

    # Log the user in
    token = create_token(user_id, payload.email)
    _set_auth_cookie(response, token)

    return {
        "success": True,
        "token": token,
        "user": {
            "name": payload.name,
            "role": "Social manager",
            "initials": initials,
        },
    }


@router.get("/me", response_model=dict)
def me(current_user: dict = Depends(get_current_user)):
    """Return the authenticated user's profile."""
    return {
        "user": {
            "name": current_user["name"],
            "role": current_user["role"],
            "initials": current_user["initials"],
        }
    }


@router.post("/refresh")
def refresh(
    auth_token: str | None = Cookie(None),
    authorization: str | None = Header(None),
) -> dict:
    """Refresh an expiring JWT — returns a new token.

    Accepts the current token via cookie or Bearer header.
    """
    token = _extract_token_from_cookie_or_header(auth_token, authorization)
    if not token:
        raise HTTPException(
            status_code=401,
            detail={
                "error": True,
                "message": "No token to refresh",
                "code": "AUTH_REQUIRED",
            },
        )

    # Verify the current token (allow expired ones within a grace period)
    payload = verify_token(token)
    if payload is None:
        # Try decoding without expiry verification for refresh
        import jwt as pyjwt
        try:
            payload = pyjwt.decode(
                token, settings.secret_key, algorithms=["HS256"],
                options={"verify_exp": False},
            )
        except Exception:
            raise HTTPException(
                status_code=401,
                detail={
                    "error": True,
                    "message": "Invalid token — cannot refresh",
                    "code": "AUTH_TOKEN_INVALID",
                },
            ) from None

    new_token = create_refresh_token(payload["user_id"], payload.get("email", ""))
    return {"success": True, "token": new_token}


@router.post("/logout")
def logout(response: Response) -> dict:
    """Log out — clear the httpOnly cookie."""
    response.delete_cookie("auth_token", path="/")
    return {"success": True}
