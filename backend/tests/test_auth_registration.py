import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.dependencies import get_db_session
from app.main import app
from app.models import Base, User
from app.security import verify_password


@pytest.fixture
def registration_client():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    test_session_factory = sessionmaker(
        bind=engine,
        autoflush=False,
        expire_on_commit=False,
    )

    def override_get_db_session():
        with test_session_factory() as session:
            yield session

    app.dependency_overrides[get_db_session] = override_get_db_session
    client = TestClient(app)

    yield client, test_session_factory

    client.close()
    app.dependency_overrides.pop(get_db_session, None)
    Base.metadata.drop_all(engine)
    engine.dispose()


def test_register_creates_user_and_returns_safe_user_details(registration_client):
    client, session_factory = registration_client
    response = client.post(
        "/api/auth/register",
        json={"email": "new.user@example.com", "password": "strong-password"},
    )

    assert response.status_code == 201
    response_data = response.json()
    assert response_data["email"] == "new.user@example.com"
    assert response_data["role"] == "user"
    assert response_data["id"] is not None
    assert "created_at" in response_data
    assert "password" not in response_data
    assert "password_hash" not in response_data

    with session_factory() as session:
        user = session.scalar(
            select(User).where(User.email == "new.user@example.com")
        )

    assert user is not None
    assert user.password_hash != "strong-password"
    assert verify_password("strong-password", user.password_hash)


def test_register_rejects_duplicate_email(registration_client):
    client, session_factory = registration_client
    payload = {"email": "same@example.com", "password": "strong-password"}

    first_response = client.post("/api/auth/register", json=payload)
    second_response = client.post("/api/auth/register", json=payload)

    assert first_response.status_code == 201
    assert second_response.status_code == 409
    assert second_response.json()["detail"] == (
        "An account with this email already exists."
    )

    with session_factory() as session:
        users = session.scalars(select(User)).all()

    assert len(users) == 1


def test_register_rejects_duplicate_email_with_different_case(registration_client):
    client, session_factory = registration_client

    first_response = client.post(
        "/api/auth/register",
        json={"email": "same@example.com", "password": "strong-password"},
    )
    second_response = client.post(
        "/api/auth/register",
        json={"email": "SAME@example.com", "password": "another-password"},
    )

    assert first_response.status_code == 201
    assert second_response.status_code == 409

    with session_factory() as session:
        users = session.scalars(select(User)).all()

    assert len(users) == 1


def test_register_rejects_invalid_email(registration_client):
    client, _ = registration_client
    response = client.post(
        "/api/auth/register",
        json={"email": "not-an-email", "password": "strong-password"},
    )

    assert response.status_code == 422


def test_register_rejects_password_shorter_than_eight_characters(
    registration_client,
):
    client, _ = registration_client
    response = client.post(
        "/api/auth/register",
        json={"email": "new.user@example.com", "password": "short"},
    )

    assert response.status_code == 422


def test_register_rejects_client_supplied_role(registration_client):
    client, session_factory = registration_client
    response = client.post(
        "/api/auth/register",
        json={
            "email": "new.user@example.com",
            "password": "strong-password",
            "role": "admin",
        },
    )

    assert response.status_code == 422

    with session_factory() as session:
        users = session.scalars(select(User)).all()

    assert users == []
