from datetime import datetime, timedelta, timezone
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
    "starts_at": (datetime.now(timezone.utc) + timedelta(days=30)).isoformat(),
    "ticket_price": "499.50",
    "seats_available": 120,
}
UPDATED_EVENT_PAYLOAD = {
    "event_code": "MUS-2028",
    "name": "Winter Music Festival",
    "venue": "City Stadium",
    "category": "festival",
    "starts_at": (datetime.now(timezone.utc) + timedelta(days=60)).isoformat(),
    "ticket_price": "799.00",
    "seats_available": 250,
}


@pytest.fixture
def event_update_client(monkeypatch):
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
            email="event.update.user@example.com",
            password_hash="unused-test-hash",
            role="user",
        )
        admin_user = User(
            email="event.update.admin@example.com",
            password_hash="unused-test-hash",
            role="admin",
        )
        session.add_all([regular_user, admin_user])
        session.commit()
        session.refresh(regular_user)
        session.refresh(admin_user)
        regular_user_id = regular_user.id
        admin_user_id = admin_user.id

        event = Event(
            **{
                **EVENT_PAYLOAD,
                "starts_at": datetime.fromisoformat(EVENT_PAYLOAD["starts_at"]),
                "ticket_price": Decimal(EVENT_PAYLOAD["ticket_price"]),
            }
        )
        session.add(event)
        session.commit()
        session.refresh(event)
        event_id = event.id

    test_app = FastAPI()
    test_app.include_router(events_router)

    def override_get_db_session():
        with session_factory() as session:
            yield session

    test_app.dependency_overrides[get_db_session] = override_get_db_session

    with TestClient(test_app) as client:
        yield client, session_factory, regular_user_id, admin_user_id, event_id

    test_app.dependency_overrides.clear()
    Base.metadata.drop_all(engine)
    engine.dispose()


def auth_headers(user_id: int, role: str) -> dict[str, str]:
    token = create_access_token(subject=str(user_id), role=role)
    return {"Authorization": f"Bearer {token}"}


def create_another_event(session_factory, event_code: str) -> Event:
    with session_factory() as session:
        event = Event(
            event_code=event_code,
            name="Other Event",
            venue="Other Venue",
            category="conference",
            starts_at=datetime.now(timezone.utc) + timedelta(days=90),
            ticket_price=Decimal("100.00"),
            seats_available=10,
        )
        session.add(event)
        session.commit()
        session.refresh(event)
        return event


def test_admin_can_update_all_event_fields(event_update_client):
    client, session_factory, _, admin_user_id, event_id = event_update_client

    response = client.put(
        f"/api/events/{event_id}",
        json=UPDATED_EVENT_PAYLOAD,
        headers=auth_headers(admin_user_id, "admin"),
    )

    assert response.status_code == 200
    data = response.json()
    assert data["id"] == event_id
    assert data["event_code"] == "MUS-2028"
    assert data["name"] == "Winter Music Festival"
    assert data["venue"] == "City Stadium"
    assert data["category"] == "festival"
    assert data["ticket_price"] == "799.00"
    assert data["seats_available"] == 250

    with session_factory() as session:
        saved_event = session.get(Event, event_id)

    assert saved_event is not None
    assert saved_event.event_code == "MUS-2028"
    assert saved_event.ticket_price == Decimal("799.00")
    assert saved_event.seats_available == 250


def test_event_update_normalizes_event_code(event_update_client):
    client, session_factory, _, admin_user_id, event_id = event_update_client
    payload = {**UPDATED_EVENT_PAYLOAD, "event_code": "  mus-2028  "}

    response = client.put(
        f"/api/events/{event_id}",
        json=payload,
        headers=auth_headers(admin_user_id, "admin"),
    )

    assert response.status_code == 200
    assert response.json()["event_code"] == "MUS-2028"

    with session_factory() as session:
        saved_event = session.get(Event, event_id)

    assert saved_event.event_code == "MUS-2028"


def test_admin_can_keep_the_existing_event_code(event_update_client):
    client, _, _, admin_user_id, event_id = event_update_client
    payload = {**UPDATED_EVENT_PAYLOAD, "event_code": "MUS-2027"}

    response = client.put(
        f"/api/events/{event_id}",
        json=payload,
        headers=auth_headers(admin_user_id, "admin"),
    )

    assert response.status_code == 200
    assert response.json()["event_code"] == "MUS-2027"


def test_duplicate_event_code_returns_conflict_without_changing_event(
    event_update_client,
):
    client, session_factory, _, admin_user_id, event_id = event_update_client
    create_another_event(session_factory, "TECH-2027")
    payload = {**UPDATED_EVENT_PAYLOAD, "event_code": "tech-2027"}

    response = client.put(
        f"/api/events/{event_id}",
        json=payload,
        headers=auth_headers(admin_user_id, "admin"),
    )

    assert response.status_code == 409
    assert response.json()["detail"] == (
        "An event with this event code already exists."
    )

    with session_factory() as session:
        saved_event = session.get(Event, event_id)

    assert saved_event.event_code == "MUS-2027"
    assert saved_event.name == "Summer Music Festival"
    assert saved_event.seats_available == 120


def test_regular_user_cannot_update_event(event_update_client):
    client, session_factory, regular_user_id, _, event_id = event_update_client

    response = client.put(
        f"/api/events/{event_id}",
        json=UPDATED_EVENT_PAYLOAD,
        headers=auth_headers(regular_user_id, "user"),
    )

    assert response.status_code == 403

    with session_factory() as session:
        saved_event = session.get(Event, event_id)

    assert saved_event.name == "Summer Music Festival"


def test_event_update_requires_authentication(event_update_client):
    client, session_factory, _, _, event_id = event_update_client

    response = client.put(
        f"/api/events/{event_id}",
        json=UPDATED_EVENT_PAYLOAD,
    )

    assert response.status_code == 401

    with session_factory() as session:
        saved_event = session.get(Event, event_id)

    assert saved_event.name == "Summer Music Festival"


def test_updating_missing_event_returns_not_found(event_update_client):
    client, _, _, admin_user_id, _ = event_update_client

    response = client.put(
        "/api/events/99999",
        json=UPDATED_EVENT_PAYLOAD,
        headers=auth_headers(admin_user_id, "admin"),
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Event not found."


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
def test_event_update_rejects_invalid_fields_without_mutation(
    event_update_client,
    invalid_fields,
):
    client, session_factory, _, admin_user_id, event_id = event_update_client
    payload = {**UPDATED_EVENT_PAYLOAD, **invalid_fields}

    response = client.put(
        f"/api/events/{event_id}",
        json=payload,
        headers=auth_headers(admin_user_id, "admin"),
    )

    assert response.status_code == 422

    with session_factory() as session:
        saved_event = session.get(Event, event_id)

    assert saved_event.event_code == "MUS-2027"
    assert saved_event.name == "Summer Music Festival"
    assert saved_event.ticket_price == Decimal("499.50")
    assert saved_event.seats_available == 120


def test_event_update_requires_a_complete_replacement_payload(event_update_client):
    client, _, _, admin_user_id, event_id = event_update_client

    response = client.put(
        f"/api/events/{event_id}",
        json={"name": "Only changing the name"},
        headers=auth_headers(admin_user_id, "admin"),
    )

    assert response.status_code == 422


def test_event_update_allows_zero_price_and_zero_available_seats(
    event_update_client,
):
    client, _, _, admin_user_id, event_id = event_update_client
    payload = {
        **UPDATED_EVENT_PAYLOAD,
        "ticket_price": "0.00",
        "seats_available": 0,
    }

    response = client.put(
        f"/api/events/{event_id}",
        json=payload,
        headers=auth_headers(admin_user_id, "admin"),
    )

    assert response.status_code == 200
    assert response.json()["ticket_price"] == "0.00"
    assert response.json()["seats_available"] == 0
