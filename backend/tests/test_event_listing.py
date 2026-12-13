from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import select, create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.dependencies import get_db_session
from app.models import Base, Event, User
from app.routers.events import router as events_router
from app.tokens import create_access_token


JWT_SECRET = "test-secret-with-at-least-32-characters"


@pytest.fixture
def event_list_client(monkeypatch):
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
            email="event.list.user@example.com",
            password_hash="unused-test-hash",
            role="user",
        )
        admin_user = User(
            email="event.list.admin@example.com",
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
    test_app.include_router(events_router)

    def override_get_db_session():
        with session_factory() as session:
            yield session

    test_app.dependency_overrides[get_db_session] = override_get_db_session

    with TestClient(test_app) as client:
        yield client, session_factory, regular_user_id, admin_user_id

    test_app.dependency_overrides.clear()
    Base.metadata.drop_all(engine)
    engine.dispose()


def auth_headers(user_id: int, role: str = "user") -> dict[str, str]:
    token = create_access_token(subject=str(user_id), role=role)
    return {"Authorization": f"Bearer {token}"}


def seed_event(
    session_factory,
    event_code: str,
    starts_at: datetime,
) -> Event:
    with session_factory() as session:
        event = Event(
            event_code=event_code,
            name=f"{event_code} Event",
            venue="Central Arena",
            category="concert",
            starts_at=starts_at,
            ticket_price=Decimal("250.00"),
            seats_available=50,
        )
        session.add(event)
        session.commit()
        session.refresh(event)
        return event


def test_list_events_requires_authentication(event_list_client):
    client, _, _, _ = event_list_client

    response = client.get("/api/events")

    assert response.status_code == 401


def test_regular_user_can_list_upcoming_events(event_list_client):
    client, session_factory, regular_user_id, _ = event_list_client
    starts_at = datetime.now(timezone.utc) + timedelta(days=2)
    seed_event(session_factory, "UPCOMING-USER", starts_at)

    response = client.get(
        "/api/events",
        headers=auth_headers(regular_user_id),
    )

    assert response.status_code == 200
    assert [event["event_code"] for event in response.json()] == [
        "UPCOMING-USER"
    ]


def test_admin_can_list_upcoming_events(event_list_client):
    client, session_factory, _, admin_user_id = event_list_client
    starts_at = datetime.now(timezone.utc) + timedelta(days=2)
    seed_event(session_factory, "UPCOMING-ADMIN", starts_at)

    response = client.get(
        "/api/events",
        headers=auth_headers(admin_user_id, role="admin"),
    )

    assert response.status_code == 200
    assert [event["event_code"] for event in response.json()] == [
        "UPCOMING-ADMIN"
    ]


def test_list_events_excludes_started_events_and_sorts_by_start_time(
    event_list_client,
):
    client, session_factory, regular_user_id, _ = event_list_client
    now = datetime.now(timezone.utc)

    seed_event(session_factory, "PAST", now - timedelta(days=1))
    seed_event(session_factory, "LATER", now + timedelta(days=5))
    seed_event(session_factory, "SOONER", now + timedelta(days=1))

    response = client.get(
        "/api/events",
        headers=auth_headers(regular_user_id),
    )

    assert response.status_code == 200
    assert [event["event_code"] for event in response.json()] == [
        "SOONER",
        "LATER",
    ]


def test_list_events_applies_skip_and_limit(event_list_client):
    client, session_factory, regular_user_id, _ = event_list_client
    now = datetime.now(timezone.utc)

    for day, event_code in enumerate(
        ["FIRST", "SECOND", "THIRD", "FOURTH"],
        start=1,
    ):
        seed_event(
            session_factory,
            event_code,
            now + timedelta(days=day),
        )

    response = client.get(
        "/api/events?skip=1&limit=2",
        headers=auth_headers(regular_user_id),
    )

    assert response.status_code == 200
    assert [event["event_code"] for event in response.json()] == [
        "SECOND",
        "THIRD",
    ]


@pytest.mark.parametrize(
    "query",
    [
        "skip=-1",
        "limit=0",
        "limit=101",
    ],
)
def test_list_events_rejects_invalid_pagination(event_list_client, query):
    client, _, regular_user_id, _ = event_list_client

    response = client.get(
        f"/api/events?{query}",
        headers=auth_headers(regular_user_id),
    )

    assert response.status_code == 422


def test_list_events_returns_empty_list_when_no_upcoming_events(
    event_list_client,
):
    client, session_factory, regular_user_id, _ = event_list_client
    seed_event(
        session_factory,
        "PAST-ONLY",
        datetime.now(timezone.utc) - timedelta(days=1),
    )

    response = client.get(
        "/api/events",
        headers=auth_headers(regular_user_id),
    )

    assert response.status_code == 200
    assert response.json() == []
