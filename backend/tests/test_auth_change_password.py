import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.dependencies import get_db_session
from app.models import Base, User
from app.routers.auth import router as auth_router
from app.security import hash_password, verify_password
from app.tokens import create_access_token


JWT_SECRET = "test-secret-with-at-least-32-characters"
CURRENT_PASSWORD = "current-secure-password"
NEW_PASSWORD = "replacement-secure-password"


@pytest.fixture
def password_client(monkeypatch):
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
            email="password.change@example.com",
            password_hash=hash_password(CURRENT_PASSWORD),
        )
        session.add(user)
        session.commit()
        session.refresh(user)
        user_id = user.id

    test_app = FastAPI()
    test_app.include_router(auth_router)

    def override_get_db_session():
        with session_factory() as session:
            yield session

    test_app.dependency_overrides[get_db_session] = override_get_db_session

    with TestClient(test_app) as client:
        yield client, session_factory, user_id

    test_app.dependency_overrides.clear()
    Base.metadata.drop_all(engine)
    engine.dispose()


def auth_headers(user_id: int) -> dict[str, str]:
    token = create_access_token(subject=str(user_id), role="user")
    return {"Authorization": f"Bearer {token}"}


def test_user_can_change_password_after_current_password_verification(
    password_client,
):
    client, session_factory, user_id = password_client

    response = client.post(
        "/api/auth/change-password",
        json={
            "current_password": CURRENT_PASSWORD,
            "new_password": NEW_PASSWORD,
        },
        headers=auth_headers(user_id),
    )

    assert response.status_code == 204
    assert response.content == b""

    with session_factory() as session:
        user = session.get(User, user_id)
        assert verify_password(NEW_PASSWORD, user.password_hash)
        assert not verify_password(CURRENT_PASSWORD, user.password_hash)


def test_change_password_rejects_an_incorrect_current_password(password_client):
    client, session_factory, user_id = password_client

    response = client.post(
        "/api/auth/change-password",
        json={
            "current_password": "incorrect-password",
            "new_password": NEW_PASSWORD,
        },
        headers=auth_headers(user_id),
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Current password is incorrect."

    with session_factory() as session:
        user = session.get(User, user_id)
        assert verify_password(CURRENT_PASSWORD, user.password_hash)


def test_change_password_rejects_reusing_the_current_password(password_client):
    client, session_factory, user_id = password_client

    response = client.post(
        "/api/auth/change-password",
        json={
            "current_password": CURRENT_PASSWORD,
            "new_password": CURRENT_PASSWORD,
        },
        headers=auth_headers(user_id),
    )

    assert response.status_code == 400
    assert response.json()["detail"] == (
        "New password must be different from the current password."
    )

    with session_factory() as session:
        user = session.get(User, user_id)
        assert verify_password(CURRENT_PASSWORD, user.password_hash)


def test_change_password_requires_authentication(password_client):
    client, session_factory, user_id = password_client

    response = client.post(
        "/api/auth/change-password",
        json={
            "current_password": CURRENT_PASSWORD,
            "new_password": NEW_PASSWORD,
        },
    )

    assert response.status_code == 401

    with session_factory() as session:
        user = session.get(User, user_id)
        assert verify_password(CURRENT_PASSWORD, user.password_hash)


@pytest.mark.parametrize(
    "payload",
    [
        {"current_password": "", "new_password": NEW_PASSWORD},
        {"current_password": CURRENT_PASSWORD, "new_password": "short"},
        {"current_password": CURRENT_PASSWORD, "new_password": "x" * 129},
        {"current_password": CURRENT_PASSWORD},
        {
            "current_password": CURRENT_PASSWORD,
            "new_password": NEW_PASSWORD,
            "role": "admin",
        },
    ],
)
def test_change_password_rejects_invalid_payloads(password_client, payload):
    client, session_factory, user_id = password_client

    response = client.post(
        "/api/auth/change-password",
        json=payload,
        headers=auth_headers(user_id),
    )

    assert response.status_code == 422

    with session_factory() as session:
        user = session.get(User, user_id)
        assert verify_password(CURRENT_PASSWORD, user.password_hash)
