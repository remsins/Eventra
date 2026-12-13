import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.dependencies import get_db_session
from app.main import app
from app.models import Base, User
from app.security import hash_password
from app.tokens import decode_access_token


JWT_SECRET = "test-secret-with-at-least-32-characters"
TEST_EMAIL = "login.user@example.com"
TEST_PASSWORD = "correct-password"


@pytest.fixture
def login_client(monkeypatch):
    monkeypatch.setenv("JWT_SECRET_KEY", JWT_SECRET)
    monkeypatch.delenv("JWT_ACCESS_TOKEN_EXPIRE_MINUTES", raising=False)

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

    with test_session_factory() as session:
        session.add(
            User(
                email=TEST_EMAIL,
                password_hash=hash_password(TEST_PASSWORD),
            )
        )
        session.commit()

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


def test_login_returns_a_signed_access_token(login_client):
    client, session_factory = login_client
    response = client.post(
        "/api/auth/login",
        json={"email": TEST_EMAIL, "password": TEST_PASSWORD},
    )

    assert response.status_code == 200
    response_data = response.json()
    assert response_data["token_type"] == "bearer"
    assert response_data["expires_in"] == 1800

    payload = decode_access_token(response_data["access_token"])
    assert payload is not None
    assert payload["sub"] == "1"
    assert payload["role"] == "user"

    with session_factory() as session:
        users = session.scalars(select(User)).all()

    assert len(users) == 1


@pytest.mark.parametrize(
    ("email", "password"),
    [
        (TEST_EMAIL, "incorrect-password"),
        ("unknown@example.com", TEST_PASSWORD),
    ],
)
def test_login_rejects_unknown_user_or_incorrect_password(
    login_client,
    email,
    password,
):
    client, _ = login_client
    response = client.post(
        "/api/auth/login",
        json={"email": email, "password": password},
    )

    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid email or password."
    assert response.headers["www-authenticate"] == "Bearer"


def test_login_normalizes_email_case(login_client):
    client, _ = login_client
    response = client.post(
        "/api/auth/login",
        json={"email": TEST_EMAIL.upper(), "password": TEST_PASSWORD},
    )

    assert response.status_code == 200


def test_login_rejects_invalid_email(login_client):
    client, _ = login_client
    response = client.post(
        "/api/auth/login",
        json={"email": "not-an-email", "password": TEST_PASSWORD},
    )

    assert response.status_code == 422


def test_login_rejects_empty_password(login_client):
    client, _ = login_client
    response = client.post(
        "/api/auth/login",
        json={"email": TEST_EMAIL, "password": ""},
    )

    assert response.status_code == 422


def test_login_rejects_extra_fields(login_client):
    client, _ = login_client
    response = client.post(
        "/api/auth/login",
        json={
            "email": TEST_EMAIL,
            "password": TEST_PASSWORD,
            "role": "admin",
        },
    )

    assert response.status_code == 422
