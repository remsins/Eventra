from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.dependencies import get_db_session
from app.models import Base, User
from app.routers.auth import router as auth_router
from app.tokens import create_access_token


JWT_SECRET = "test-secret-with-at-least-32-characters"


def make_headers(user_id: int, role: str) -> dict[str, str]:
    token = create_access_token(subject=str(user_id), role=role)
    return {"Authorization": f"Bearer {token}"}


def test_auth_me_returns_authenticated_user_profile(monkeypatch):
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
            email="profile.user@example.com",
            password_hash="unused-test-hash",
            role="user",
        )
        admin_user = User(
            email="profile.admin@example.com",
            password_hash="unused-test-hash",
            role="admin",
        )
        session.add_all([regular_user, admin_user])
        session.commit()
        session.refresh(regular_user)
        session.refresh(admin_user)
        user_id = regular_user.id
        admin_id = admin_user.id

    test_app = FastAPI()
    test_app.include_router(auth_router)

    def override_get_db_session():
        with session_factory() as session:
            yield session

    test_app.dependency_overrides[get_db_session] = override_get_db_session

    try:
        with TestClient(test_app) as client:
            user_response = client.get("/api/auth/me", headers=make_headers(user_id, "user"))
            admin_response = client.get("/api/auth/me", headers=make_headers(admin_id, "admin"))
            missing_response = client.get("/api/auth/me")

        assert user_response.status_code == 200
        assert user_response.json()["id"] == user_id
        assert user_response.json()["email"] == "profile.user@example.com"
        assert user_response.json()["role"] == "user"
        assert user_response.json()["created_at"] is not None

        assert admin_response.status_code == 200
        assert admin_response.json()["id"] == admin_id
        assert admin_response.json()["role"] == "admin"
        assert missing_response.status_code == 401
    finally:
        test_app.dependency_overrides.clear()
        Base.metadata.drop_all(engine)
        engine.dispose()
