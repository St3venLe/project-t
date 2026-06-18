"""JWT token creation and verification for Project T auth."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import jwt

from app.config import settings

ALGORITHM = "HS256"
TOKEN_EXPIRE_HOURS = 24


def create_token(user_id: int, email: str) -> str:
    """Create a signed JWT for the given user.

    Args:
        user_id: The user's database ID.
        email: The user's email address.

    Returns:
        A signed JWT string.
    """
    now = datetime.now(timezone.utc)
    payload = {
        "user_id": user_id,
        "email": email,
        "iat": now,
        "exp": now + timedelta(hours=TOKEN_EXPIRE_HOURS),
    }
    return jwt.encode(payload, settings.secret_key, algorithm=ALGORITHM)


def verify_token(token: str) -> dict | None:
    """Validate a JWT and return its payload.

    Args:
        token: The JWT string to validate.

    Returns:
        Decoded payload dict on success, or None if the token is
        expired, malformed, or signed with a different key.
    """
    try:
        payload = jwt.decode(token, settings.secret_key, algorithms=[ALGORITHM])
        return payload
    except jwt.ExpiredSignatureError:
        return None
    except jwt.InvalidTokenError:
        return None


def create_refresh_token(user_id: int, email: str) -> str:
    """Create a new JWT from an existing valid or recently-expired token's payload.

    Uses the same expiry window as create_token.
    """
    return create_token(user_id, email)
