from decimal import Decimal

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import func, select, create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.dependencies import get_db_session
from app.models import Base, Event, User
from app.routers.events import router as events_router
from app.tokens import create_access_token


JWT_SECRET = "test-secret-with-at-least-32-characters"
EVENT_PAYLOAD = {
    "event_code": "MUS-2027",
    "name": "Summer Music Festival",
    "venue": "Central Arena",
    "category": "concert",
    "starts_at": "2027-05-10T18:00:00+05:30",
    "ticket_price": "499.50",
    "seats_available": 120,
}


@pytest.fixture
def event_client(monkeypatch):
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
            email="event.user@example.com",
            password_hash="unused-test-hash",
            role="user",
        )
        admin_user = User(
            email="event.admin@example.com",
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


def admin_headers(admin_user_id: int) -> dict[str, str]:
    token = create_access_token(subject=str(admin_user_id), role="admin")
    return {"Authorization": f"Bearer {token}"}


def user_headers(user_id: int) -> dict[str, str]:
    token = create_access_token(subject=str(user_id), role="user")
    return {"Authorization": f"Bearer {token}"}


def test_admin_can_create_event_and_persist_all_fields(event_client):
    client, session_factory, _, admin_user_id = event_client

    response = client.post(
        "/api/events",
        json=EVENT_PAYLOAD,
        headers=admin_headers(admin_user_id),
    )

    assert response.status_code == 201
    response_data = response.json()
    assert response_data["event_code"] == "MUS-2027"
    assert response_data["name"] == "Summer Music Festival"
    assert response_data["venue"] == "Central Arena"
    assert response_data["category"] == "concert"
    assert Decimal(str(response_data["ticket_price"])) == Decimal("499.50")
    assert response_data["seats_available"] == 120
    assert response_data["id"] is not None
    assert response_data["created_at"] is not None

    with session_factory() as session:
        event = session.scalar(
            select(Event).where(Event.event_code == "MUS-2027")
        )

    assert event is not None
    assert event.ticket_price == Decimal("499.50")
    assert event.seats_available == 120


def test_event_code_is_normalized_before_persistence(event_client):
    client, session_factory, _, admin_user_id = event_client
    payload = {**EVENT_PAYLOAD, "event_code": "  mus-2027  "}

    response = client.post(
        "/api/events",
        json=payload,
        headers=admin_headers(admin_user_id),
    )

    assert response.status_code == 201
    assert response.json()["event_code"] == "MUS-2027"

    with session_factory() as session:
        event = session.scalar(select(Event))

    assert event.event_code == "MUS-2027"


def test_regular_user_cannot_create_event(event_client):
    client, session_factory, regular_user_id, _ = event_client

    response = client.post(
        "/api/events",
        json=EVENT_PAYLOAD,
        headers=user_headers(regular_user_id),
    )

    assert response.status_code == 403

    with session_factory() as session:
        assert session.scalar(select(func.count()).select_from(Event)) == 0


def test_event_creation_requires_authentication(event_client):
    client, session_factory, _, _ = event_client

    response = client.post("/api/events", json=EVENT_PAYLOAD)

    assert response.status_code == 401

    with session_factory() as session:
        assert session.scalar(select(func.count()).select_from(Event)) == 0


def test_duplicate_event_code_returns_conflict(event_client):
    client, session_factory, _, admin_user_id = event_client
    headers = admin_headers(admin_user_id)

    first_response = client.post(
        "/api/events",
        json=EVENT_PAYLOAD,
        headers=headers,
    )
    second_response = client.post(
        "/api/events",
        json={**EVENT_PAYLOAD, "event_code": "mus-2027"},
        headers=headers,
    )

    assert first_response.status_code == 201
    assert second_response.status_code == 409
    assert second_response.json()["detail"] == (
        "An event with this event code already exists."
    )

    with session_factory() as session:
        assert session.scalar(select(func.count()).select_from(Event)) == 1


@pytest.mark.parametrize(
    "invalid_fields",
    [
        {"ticket_price": "-0.01"},
        {"seats_available": -1},
        {"starts_at": "2027-05-10T18:00:00"},
        {"ticket_price": "10.999"},
        {"name": "   "},
        {"venue": ""},
        {"category": "   "},
        {"event_code": "  "},
        {"unexpected": "not-allowed"},
    ],
)
def test_event_creation_rejects_invalid_fields(event_client, invalid_fields):
    client, session_factory, _, admin_user_id = event_client
    payload = {**EVENT_PAYLOAD, **invalid_fields}

    response = client.post(
        "/api/events",
        json=payload,
        headers=admin_headers(admin_user_id),
    )

    assert response.status_code == 422

    with session_factory() as session:
        assert session.scalar(select(func.count()).select_from(Event)) == 0


def test_event_creation_allows_zero_price_and_zero_available_seats(event_client):
    client, _, _, admin_user_id = event_client
    payload = {
        **EVENT_PAYLOAD,
        "event_code": "FREE-2027",
        "ticket_price": "0.00",
        "seats_available": 0,
    }

    response = client.post(
        "/api/events",
        json=payload,
        headers=admin_headers(admin_user_id),
    )

    assert response.status_code == 201
    assert Decimal(str(response.json()["ticket_price"])) == Decimal("0.00")
    assert response.json()["seats_available"] == 0
