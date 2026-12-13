from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import func, select, create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.dependencies import get_db_session
from app.models import Base, Booking, Event, User
from app.routers.events import router as events_router
from app.tokens import create_access_token


JWT_SECRET = "test-secret-with-at-least-32-characters"


@pytest.fixture
def event_delete_client(monkeypatch):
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
            email="event.delete.user@example.com",
            password_hash="unused-test-hash",
            role="user",
        )
        admin_user = User(
            email="event.delete.admin@example.com",
            password_hash="unused-test-hash",
            role="admin",
        )
        event = Event(
            event_code="DELETE-2027",
            name="Event to Delete",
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


def test_admin_can_delete_event_and_remove_it_from_database(event_delete_client):
    client, session_factory, _, admin_user_id, event_id = event_delete_client

    response = client.delete(
        f"/api/events/{event_id}",
        headers=auth_headers(admin_user_id, "admin"),
    )

    assert response.status_code == 204
    assert response.content == b""

    with session_factory() as session:
        assert session.get(Event, event_id) is None
        assert session.scalar(select(func.count()).select_from(Event)) == 0


def test_regular_user_cannot_delete_event(event_delete_client):
    client, session_factory, regular_user_id, _, event_id = event_delete_client

    response = client.delete(
        f"/api/events/{event_id}",
        headers=auth_headers(regular_user_id, "user"),
    )

    assert response.status_code == 403

    with session_factory() as session:
        assert session.get(Event, event_id) is not None


def test_deleting_event_requires_authentication(event_delete_client):
    client, session_factory, _, _, event_id = event_delete_client

    response = client.delete(f"/api/events/{event_id}")

    assert response.status_code == 401

    with session_factory() as session:
        assert session.get(Event, event_id) is not None


def test_deleting_missing_event_returns_not_found(event_delete_client):
    client, _, _, admin_user_id, _ = event_delete_client

    response = client.delete(
        "/api/events/99999",
        headers=auth_headers(admin_user_id, "admin"),
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Event not found."


def test_deleting_event_twice_returns_not_found(event_delete_client):
    client, _, _, admin_user_id, event_id = event_delete_client
    headers = auth_headers(admin_user_id, "admin")

    first_response = client.delete(
        f"/api/events/{event_id}",
        headers=headers,
    )
    second_response = client.delete(
        f"/api/events/{event_id}",
        headers=headers,
    )

    assert first_response.status_code == 204
    assert second_response.status_code == 404


def test_invalid_event_id_returns_validation_error(event_delete_client):
    client, session_factory, _, admin_user_id, event_id = event_delete_client

    response = client.delete(
        "/api/events/not-an-integer",
        headers=auth_headers(admin_user_id, "admin"),
    )

    assert response.status_code == 422

    with session_factory() as session:
        assert session.get(Event, event_id) is not None



def test_admin_cannot_delete_event_with_booking_history(event_delete_client):
    client, session_factory, regular_user_id, admin_user_id, event_id = (
        event_delete_client
    )

    with session_factory() as session:
        booking = Booking(
            user_id=regular_user_id,
            event_id=event_id,
            tickets=2,
            total_price=Decimal("500.00"),
        )
        session.add(booking)
        session.commit()
        booking_id = booking.id

    response = client.delete(
        f"/api/events/{event_id}",
        headers=auth_headers(admin_user_id, "admin"),
    )

    assert response.status_code == 409
    assert response.json()["detail"] == (
        "An event with existing bookings cannot be deleted."
    )

    with session_factory() as session:
        assert session.get(Event, event_id) is not None
        assert session.get(Booking, booking_id) is not None
