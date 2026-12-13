from datetime import datetime, timedelta, timezone

import jwt
import pytest

from app.tokens import (
    create_access_token,
    decode_access_token,
    get_access_token_expire_minutes,
    get_jwt_secret,
)


VALID_SECRET = "test-secret-with-at-least-32-characters"


def test_jwt_secret_must_be_configured(monkeypatch):
    monkeypatch.delenv("JWT_SECRET_KEY", raising=False)

    with pytest.raises(RuntimeError, match="JWT_SECRET_KEY"):
        get_jwt_secret()


def test_jwt_secret_must_be_at_least_32_bytes(monkeypatch):
    monkeypatch.setenv("JWT_SECRET_KEY", "too-short")

    with pytest.raises(ValueError, match="32 bytes"):
        get_jwt_secret()


def test_access_token_expiration_defaults_to_thirty_minutes(monkeypatch):
    monkeypatch.delenv("JWT_ACCESS_TOKEN_EXPIRE_MINUTES", raising=False)

    assert get_access_token_expire_minutes() == 30


def test_access_token_expiration_rejects_non_positive_values(monkeypatch):
    monkeypatch.setenv("JWT_ACCESS_TOKEN_EXPIRE_MINUTES", "0")

    with pytest.raises(ValueError, match="positive integer"):
        get_access_token_expire_minutes()


def test_create_access_token_includes_subject_role_and_expiration(monkeypatch):
    monkeypatch.setenv("JWT_SECRET_KEY", VALID_SECRET)

    token = create_access_token(subject="42", role="user")
    payload = jwt.decode(token, VALID_SECRET, algorithms=["HS256"])

    assert payload["sub"] == "42"
    assert payload["role"] == "user"
    assert payload["exp"] > payload["iat"]


def test_decode_access_token_returns_verified_claims(monkeypatch):
    monkeypatch.setenv("JWT_SECRET_KEY", VALID_SECRET)
    token = create_access_token(subject="42", role="admin")

    payload = decode_access_token(token)

    assert payload is not None
    assert payload["sub"] == "42"
    assert payload["role"] == "admin"


def test_decode_access_token_rejects_invalid_signature(monkeypatch):
    monkeypatch.setenv("JWT_SECRET_KEY", VALID_SECRET)
    token = jwt.encode(
        {
            "sub": "42",
            "role": "user",
            "iat": datetime.now(timezone.utc),
            "exp": datetime.now(timezone.utc) + timedelta(minutes=5),
        },
        "different-secret-that-is-at-least-32-bytes",
        algorithm="HS256",
    )

    assert decode_access_token(token) is None


def test_decode_access_token_rejects_expired_token(monkeypatch):
    monkeypatch.setenv("JWT_SECRET_KEY", VALID_SECRET)
    token = jwt.encode(
        {
            "sub": "42",
            "role": "user",
            "iat": datetime.now(timezone.utc) - timedelta(minutes=2),
            "exp": datetime.now(timezone.utc) - timedelta(minutes=1),
        },
        VALID_SECRET,
        algorithm="HS256",
    )

    assert decode_access_token(token) is None


def test_decode_access_token_rejects_missing_required_claims(monkeypatch):
    monkeypatch.setenv("JWT_SECRET_KEY", VALID_SECRET)
    token = jwt.encode({"sub": "42"}, VALID_SECRET, algorithm="HS256")

    assert decode_access_token(token) is None


def test_decode_access_token_rejects_unsupported_role(monkeypatch):
    monkeypatch.setenv("JWT_SECRET_KEY", VALID_SECRET)
    token = jwt.encode(
        {
            "sub": "42",
            "role": "superuser",
            "iat": datetime.now(timezone.utc),
            "exp": datetime.now(timezone.utc) + timedelta(minutes=5),
        },
        VALID_SECRET,
        algorithm="HS256",
    )

    assert decode_access_token(token) is None
