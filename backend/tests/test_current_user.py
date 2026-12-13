from datetime import timedelta

import jwt
import pytest
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.dependencies import get_current_user, get_db_session
from app.models import Base, User
from app.security import hash_password
from app.tokens import create_access_token


JWT_SECRET = "test-secret-with-at-least-32-characters"
OTHER_SECRET = "different-test-secret-with-at-least-32-bytes"


@pytest.fixture
def authenticated_client(monkeypatch):
    monkeypatch.setenv("JWT_SECRET_KEY", JWT_SECRET)

    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    session_factory = sessionmaker(
        bind=engine,
        autoflush=False,
        expire_on_commit=False,
    )

    with session_factory() as session:
        user = User(
            email="auth.user@example.com",
            password_hash=hash_password("correct-password"),
        )
        session.add(user)
        session.commit()
        session.refresh(user)
        user_id = user.id

    test_app = FastAPI()

    @test_app.get("/protected")
    def protected_endpoint(
        current_user: User = Depends(get_current_user),
    ):
        return {
            "id": current_user.id,
            "email": current_user.email,
            "role": current_user.role,
        }

    def override_get_db_session():
        with session_factory() as session:
            yield session

    test_app.dependency_overrides[get_db_session] = override_get_db_session

    with TestClient(test_app) as client:
        yield client, user_id

    test_app.dependency_overrides.clear()
    Base.metadata.drop_all(engine)
    engine.dispose()


def test_current_user_returns_user_for_valid_bearer_token(authenticated_client):
    client, user_id = authenticated_client
    token = create_access_token(subject=str(user_id), role="user")

    response = client.get(
        "/protected",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    assert response.json() == {
        "id": user_id,
        "email": "auth.user@example.com",
        "role": "user",
    }


def test_current_user_rejects_missing_token(authenticated_client):
    client, _ = authenticated_client

    response = client.get("/protected")

    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"


def test_current_user_rejects_non_bearer_authorization(authenticated_client):
    client, _ = authenticated_client

    response = client.get(
        "/protected",
        headers={"Authorization": "Basic dXNlcjpwYXNz"},
    )

    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"


def test_current_user_rejects_malformed_token(authenticated_client):
    client, _ = authenticated_client

    response = client.get(
        "/protected",
        headers={"Authorization": "Bearer not-a-jwt"},
    )

    assert response.status_code == 401


def test_current_user_rejects_token_with_invalid_signature(authenticated_client):
    client, user_id = authenticated_client
    token = jwt.encode(
        {"sub": str(user_id), "role": "user"},
        OTHER_SECRET,
        algorithm="HS256",
    )

    response = client.get(
        "/protected",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 401


def test_current_user_rejects_expired_token(authenticated_client):
    client, user_id = authenticated_client
    token = create_access_token(
        subject=str(user_id),
        role="user",
        expires_delta=timedelta(seconds=-1),
    )

    response = client.get(
        "/protected",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 401


def test_current_user_rejects_unknown_user(authenticated_client):
    client, _ = authenticated_client
    token = create_access_token(subject="99999", role="user")

    response = client.get(
        "/protected",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 401


def test_current_user_rejects_token_with_outdated_role(authenticated_client):
    client, user_id = authenticated_client
    token = create_access_token(subject=str(user_id), role="admin")

    response = client.get(
        "/protected",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 401
