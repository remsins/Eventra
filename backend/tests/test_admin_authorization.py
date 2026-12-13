import pytest
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.dependencies import get_current_admin_user, get_db_session
from app.models import Base, User
from app.tokens import create_access_token


JWT_SECRET = "test-secret-with-at-least-32-characters"


@pytest.fixture
def admin_client(monkeypatch):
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
        regular_user = User(
            email="regular@example.com",
            password_hash="unused-test-hash",
            role="user",
        )
        admin_user = User(
            email="admin@example.com",
            password_hash="unused-test-hash",
            role="admin",
        )
        session.add_all([regular_user, admin_user])
        session.commit()
        session.refresh(regular_user)
        session.refresh(admin_user)
        regular_user_id = regular_user.id
        admin_user_id = admin_user.id

    test_app = FastAPI()

    @test_app.get("/admin")
    def admin_endpoint(
        current_admin: User = Depends(get_current_admin_user),
    ):
        return {
            "id": current_admin.id,
            "email": current_admin.email,
            "role": current_admin.role,
        }

    def override_get_db_session():
        with session_factory() as session:
            yield session

    test_app.dependency_overrides[get_db_session] = override_get_db_session

    with TestClient(test_app) as client:
        yield client, regular_user_id, admin_user_id

    test_app.dependency_overrides.clear()
    Base.metadata.drop_all(engine)
    engine.dispose()


def test_admin_dependency_allows_authenticated_admin(admin_client):
    client, _, admin_user_id = admin_client
    token = create_access_token(subject=str(admin_user_id), role="admin")

    response = client.get(
        "/admin",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    assert response.json() == {
        "id": admin_user_id,
        "email": "admin@example.com",
        "role": "admin",
    }


def test_admin_dependency_rejects_regular_user(admin_client):
    client, regular_user_id, _ = admin_client
    token = create_access_token(subject=str(regular_user_id), role="user")

    response = client.get(
        "/admin",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 403
    assert response.json()["detail"] == "Administrator access required."


def test_admin_dependency_rejects_missing_token(admin_client):
    client, _, _ = admin_client

    response = client.get("/admin")

    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"


def test_admin_dependency_rejects_regular_user_with_admin_claim(admin_client):
    client, regular_user_id, _ = admin_client
    token = create_access_token(subject=str(regular_user_id), role="admin")

    response = client.get(
        "/admin",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 401
