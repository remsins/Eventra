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
def add_seats_client(monkeypatch):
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
            email="add.seats.user@example.com",
            password_hash="unused-test-hash",
            role="user",
        )
        admin_user = User(
            email="add.seats.admin@example.com",
            password_hash="unused-test-hash",
            role="admin",
        )
        event = Event(
            event_code="SEATS-2027",
            name="Event for Additional Seats",
            venue="Central Arena",
            category="concert",
            starts_at=datetime.now(timezone.utc) + timedelta(days=30),
            ticket_price=Decimal("250.00"),
            seats_available=50,
        )
        session.add_all([regular_user, admin_user, event])
        session.commit()
        session.refresh(regular_user)
        session.refresh(admin_user)
        session.refresh(event)
        regular_user_id = regular_user.id
        admin_user_id = admin_user.id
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


def test_admin_can_add_seats_and_persist_new_total(add_seats_client):
    client, session_factory, _, admin_user_id, event_id = add_seats_client

    response = client.post(
        f"/api/events/{event_id}/add-seats",
        json={"seats": 50},
        headers=auth_headers(admin_user_id, "admin"),
    )

    assert response.status_code == 200
    assert response.json()["id"] == event_id
    assert response.json()["seats_available"] == 100

    with session_factory() as session:
        saved_event = session.get(Event, event_id)

    assert saved_event is not None
    assert saved_event.seats_available == 100


def test_adding_seats_increments_existing_inventory(add_seats_client):
    client, session_factory, _, admin_user_id, event_id = add_seats_client
    headers = auth_headers(admin_user_id, "admin")

    first_response = client.post(
        f"/api/events/{event_id}/add-seats",
        json={"seats": 10},
        headers=headers,
    )
    second_response = client.post(
        f"/api/events/{event_id}/add-seats",
        json={"seats": 15},
        headers=headers,
    )

    assert first_response.status_code == 200
    assert first_response.json()["seats_available"] == 60
    assert second_response.status_code == 200
    assert second_response.json()["seats_available"] == 75

    with session_factory() as session:
        saved_event = session.scalar(select(Event).where(Event.id == event_id))

    assert saved_event.seats_available == 75


def test_regular_user_cannot_add_seats(add_seats_client):
    client, session_factory, regular_user_id, _, event_id = add_seats_client

    response = client.post(
        f"/api/events/{event_id}/add-seats",
        json={"seats": 50},
        headers=auth_headers(regular_user_id, "user"),
    )

    assert response.status_code == 403

    with session_factory() as session:
        saved_event = session.get(Event, event_id)

    assert saved_event.seats_available == 50


def test_adding_seats_requires_authentication(add_seats_client):
    client, session_factory, _, _, event_id = add_seats_client

    response = client.post(
        f"/api/events/{event_id}/add-seats",
        json={"seats": 50},
    )

    assert response.status_code == 401

    with session_factory() as session:
        saved_event = session.get(Event, event_id)

    assert saved_event.seats_available == 50


def test_adding_seats_to_missing_event_returns_not_found(add_seats_client):
    client, _, _, admin_user_id, _ = add_seats_client

    response = client.post(
        "/api/events/99999/add-seats",
        json={"seats": 50},
        headers=auth_headers(admin_user_id, "admin"),
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Event not found."


@pytest.mark.parametrize(
    "payload",
    [
        {"seats": 0},
        {"seats": -1},
        {"seats": 1.5},
        {"seats": "10"},
        {"seats": True},
        {},
        {"seats": 10, "unexpected": "not-allowed"},
    ],
)
def test_adding_seats_rejects_invalid_payload_without_mutation(
    add_seats_client,
    payload,
):
    client, session_factory, _, admin_user_id, event_id = add_seats_client

    response = client.post(
        f"/api/events/{event_id}/add-seats",
        json=payload,
        headers=auth_headers(admin_user_id, "admin"),
    )

    assert response.status_code == 422

    with session_factory() as session:
        saved_event = session.get(Event, event_id)

    assert saved_event.seats_available == 50


def test_invalid_event_id_returns_validation_error(add_seats_client):
    client, session_factory, _, admin_user_id, event_id = add_seats_client

    response = client.post(
        "/api/events/not-an-integer/add-seats",
        json={"seats": 50},
        headers=auth_headers(admin_user_id, "admin"),
    )

    assert response.status_code == 422

    with session_factory() as session:
        assert session.get(Event, event_id).seats_available == 50
