import os
from datetime import datetime, timedelta, timezone
from typing import Any

import jwt
from jwt.exceptions import InvalidTokenError


JWT_ALGORITHM = "HS256"
JWT_SECRET_ENV = "JWT_SECRET_KEY"
JWT_EXPIRATION_ENV = "JWT_ACCESS_TOKEN_EXPIRE_MINUTES"
DEFAULT_ACCESS_TOKEN_EXPIRE_MINUTES = 30
ALLOWED_ROLES = {"user", "admin"}


def get_jwt_secret() -> str:
    """Read the signing secret and require at least 32 UTF-8 bytes."""
    secret = os.getenv(JWT_SECRET_ENV)

    if not secret:
        raise RuntimeError(f"{JWT_SECRET_ENV} environment variable is required")

    if len(secret.encode("utf-8")) < 32:
        raise ValueError(f"{JWT_SECRET_ENV} must contain at least 32 bytes")

    return secret


def get_access_token_expire_minutes() -> int:
    """Read the access-token lifetime, defaulting to 30 minutes."""
    configured_minutes = os.getenv(
        JWT_EXPIRATION_ENV,
        str(DEFAULT_ACCESS_TOKEN_EXPIRE_MINUTES),
    )

    try:
        expire_minutes = int(configured_minutes)
    except ValueError as error:
        raise ValueError(
            f"{JWT_EXPIRATION_ENV} must be a positive integer"
        ) from error

    if expire_minutes <= 0:
        raise ValueError(f"{JWT_EXPIRATION_ENV} must be a positive integer")

    return expire_minutes


def create_access_token(
    subject: str,
    role: str,
    expires_delta: timedelta | None = None,
) -> str:
    """Create a signed HS256 token with subject, role, and expiry claims."""
    if not subject.isdigit():
        raise ValueError("Token subject must be a numeric user ID")

    if role not in ALLOWED_ROLES:
        raise ValueError("Token role is not supported")

    now = datetime.now(timezone.utc)
    expires_at = now + (
        expires_delta
        if expires_delta is not None
        else timedelta(minutes=get_access_token_expire_minutes())
    )
    payload = {
        "sub": subject,
        "role": role,
        "iat": now,
        "exp": expires_at,
    }

    return jwt.encode(payload, get_jwt_secret(), algorithm=JWT_ALGORITHM)


def decode_access_token(token: str) -> dict[str, Any] | None:
    """Return verified claims, or None when the token is invalid or expired."""
    try:
        payload = jwt.decode(
            token,
            get_jwt_secret(),
            algorithms=[JWT_ALGORITHM],
            options={"require": ["sub", "role", "iat", "exp"]},
        )
    except (InvalidTokenError, RuntimeError, ValueError):
        return None

    subject = payload.get("sub")
    role = payload.get("role")

    if not isinstance(subject, str) or not subject.isdigit():
        return None

    if role not in ALLOWED_ROLES:
        return None

    return payload
