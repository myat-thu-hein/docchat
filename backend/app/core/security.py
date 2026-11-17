"""Passwords (bcrypt), JWTs and auth cookies.

Two tokens, both in httpOnly cookies (JavaScript can't read them, so XSS can't steal them):
- access token: short-lived (15 min), sent with every request.
- refresh token: long-lived (7 days), only used to get a new access token.

Both carry the user's `token_version`. Logging out bumps that number, which
instantly invalidates every token issued before (on all devices).
"""

import secrets
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Literal

import bcrypt
import jwt
from fastapi import Response

from app.core.config import get_settings

ACCESS_COOKIE = "docchat_access"
REFRESH_COOKIE = "docchat_refresh"
JWT_ALGORITHM = "HS256"
BCRYPT_MAX_BYTES = 72  # bcrypt ignores (newer versions reject) anything longer

TokenType = Literal["access", "refresh"]

# Hash of a random password: used to spend the same time on unknown emails as on
# wrong passwords, so login timing doesn't reveal which emails are registered.
_DUMMY_HASH = bcrypt.hashpw(secrets.token_bytes(16), bcrypt.gensalt()).decode()


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


def verify_password(password: str, hashed: str | None) -> bool:
    encoded = password.encode()
    if len(encoded) > BCRYPT_MAX_BYTES:
        return False
    if hashed is None:
        bcrypt.checkpw(encoded, _DUMMY_HASH.encode())
        return False
    return bcrypt.checkpw(encoded, hashed.encode())


@dataclass(frozen=True)
class TokenPayload:
    user_id: uuid.UUID
    version: int
    type: TokenType


def create_token(user_id: uuid.UUID, version: int, token_type: TokenType) -> str:
    settings = get_settings()
    now = datetime.now(UTC)
    lifetime = (
        timedelta(minutes=settings.access_token_minutes)
        if token_type == "access"
        else timedelta(days=settings.refresh_token_days)
    )
    payload = {
        "sub": str(user_id),
        "ver": version,
        "type": token_type,
        "iat": now,
        "exp": now + lifetime,
        "jti": secrets.token_hex(8),
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=JWT_ALGORITHM)


def decode_token(token: str, expected_type: TokenType) -> TokenPayload | None:
    """Return the payload, or None if the token is invalid, expired or the wrong type."""
    try:
        data = jwt.decode(token, get_settings().jwt_secret, algorithms=[JWT_ALGORITHM])
        if data.get("type") != expected_type:
            return None
        return TokenPayload(
            user_id=uuid.UUID(data["sub"]), version=int(data["ver"]), type=expected_type
        )
    except (jwt.PyJWTError, KeyError, ValueError):
        return None


def set_auth_cookies(response: Response, user_id: uuid.UUID, version: int) -> None:
    settings = get_settings()
    common = {
        "httponly": True,
        "secure": settings.cookie_secure,
        "samesite": settings.cookie_samesite,
        "domain": settings.cookie_domain,
        "path": "/",
    }
    response.set_cookie(
        ACCESS_COOKIE,
        create_token(user_id, version, "access"),
        max_age=settings.access_token_minutes * 60,
        **common,  # type: ignore[arg-type]
    )
    response.set_cookie(
        REFRESH_COOKIE,
        create_token(user_id, version, "refresh"),
        max_age=settings.refresh_token_days * 86400,
        **common,  # type: ignore[arg-type]
    )


def clear_auth_cookies(response: Response) -> None:
    settings = get_settings()
    for name in (ACCESS_COOKIE, REFRESH_COOKIE):
        response.delete_cookie(
            name,
            path="/",
            domain=settings.cookie_domain,
            secure=settings.cookie_secure,
            httponly=True,
            samesite=settings.cookie_samesite,
        )
