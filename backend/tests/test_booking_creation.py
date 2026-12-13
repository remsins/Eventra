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
def booking_client(monkeypatch):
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
            email="booking.user@example.com",
            password_hash="unused-test-hash",
            role="user",
        )
        admin_user = User(
            email="booking.admin@example.com",
            password_hash="unused-test-hash",
            role="admin",
        )
        event = Event(
            event_code="BOOK-2027",
            name="Booking Test Concert",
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


def auth_headers(user_id: int, role: str = "user") -> dict[str, str]:
    token = create_access_token(subject=str(user_id), role=role)
    return {"Authorization": f"Bearer {token}"}


def test_user_can_book_tickets_and_receive_booking_details(booking_client):
    client, session_factory, user_id, _, event_id = booking_client

    response = client.post(
        f"/api/events/{event_id}/book",
        json={"tickets": 2},
        headers=auth_headers(user_id),
    )

    assert response.status_code == 201
    data = response.json()
    assert data["id"] is not None
    assert data["user_id"] == user_id
    assert data["event_id"] == event_id
    assert data["tickets"] == 2
    assert Decimal(data["total_price"]) == Decimal("500.00")
    assert data["status"] == "confirmed"
    assert data["booked_at"] is not None

    with session_factory() as session:
        event = session.get(Event, event_id)
        booking = session.get(Booking, data["id"])

    assert event.seats_available == 48
    assert booking is not None
    assert booking.user_id == user_id
    assert booking.event_id == event_id
    assert booking.tickets == 2
    assert booking.total_price == Decimal("500.00")
    assert booking.status == "confirmed"


def test_admin_can_book_tickets_as_an_authenticated_user(booking_client):
    client, session_factory, _, admin_user_id, event_id = booking_client

    response = client.post(
        f"/api/events/{event_id}/book",
        json={"tickets": 1},
        headers=auth_headers(admin_user_id, role="admin"),
    )

    assert response.status_code == 201
    assert response.json()["user_id"] == admin_user_id

    with session_factory() as session:
        assert session.get(Event, event_id).seats_available == 49


def test_booking_records_price_at_time_of_booking(booking_client):
    client, session_factory, user_id, _, event_id = booking_client

    response = client.post(
        f"/api/events/{event_id}/book",
        json={"tickets": 3},
        headers=auth_headers(user_id),
    )
    assert response.status_code == 201

    with session_factory() as session:
        event = session.get(Event, event_id)
        event.ticket_price = Decimal("900.00")
        session.commit()
        booking = session.get(Booking, response.json()["id"])

    assert booking.total_price == Decimal("750.00")


def test_booking_requires_authentication_without_changing_seats(booking_client):
    client, session_factory, _, _, event_id = booking_client

    response = client.post(
        f"/api/events/{event_id}/book",
        json={"tickets": 2},
    )

    assert response.status_code == 401

    with session_factory() as session:
        assert session.get(Event, event_id).seats_available == 50
        assert session.scalar(select(func.count()).select_from(Booking)) == 0


def test_booking_missing_event_returns_not_found(booking_client):
    client, session_factory, user_id, _, _ = booking_client

    response = client.post(
        "/api/events/99999/book",
        json={"tickets": 2},
        headers=auth_headers(user_id),
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Event not found."


def test_booking_past_event_is_rejected_without_mutation(booking_client):
    client, session_factory, user_id, _, event_id = booking_client
    with session_factory() as session:
        event = session.get(Event, event_id)
        event.starts_at = datetime.now(timezone.utc) - timedelta(minutes=1)
        session.commit()

    response = client.post(
        f"/api/events/{event_id}/book",
        json={"tickets": 2},
        headers=auth_headers(user_id),
    )

    assert response.status_code == 409
    assert response.json()["detail"] == (
        "This event has already started and cannot be booked."
    )

    with session_factory() as session:
        assert session.get(Event, event_id).seats_available == 50
        assert session.scalar(select(func.count()).select_from(Booking)) == 0


def test_booking_more_tickets_than_available_is_rejected_without_mutation(
    booking_client,
):
    client, session_factory, user_id, _, event_id = booking_client

    response = client.post(
        f"/api/events/{event_id}/book",
        json={"tickets": 51},
        headers=auth_headers(user_id),
    )

    assert response.status_code == 409
    assert response.json()["detail"] == "Not enough seats available."

    with session_factory() as session:
        assert session.get(Event, event_id).seats_available == 50
        assert session.scalar(select(func.count()).select_from(Booking)) == 0


@pytest.mark.parametrize(
    "payload",
    [
        {"tickets": 0},
        {"tickets": -1},
        {"tickets": 1.5},
        {"tickets": "2"},
        {"tickets": True},
        {},
        {"tickets": 2, "unexpected": "not-allowed"},
    ],
)
def test_booking_rejects_invalid_ticket_count_without_mutation(
    booking_client,
    payload,
):
    client, session_factory, user_id, _, event_id = booking_client

    response = client.post(
        f"/api/events/{event_id}/book",
        json=payload,
        headers=auth_headers(user_id),
    )

    assert response.status_code == 422

    with session_factory() as session:
        assert session.get(Event, event_id).seats_available == 50
        assert session.scalar(select(func.count()).select_from(Booking)) == 0


def test_invalid_event_id_returns_validation_error(booking_client):
    client, session_factory, user_id, _, event_id = booking_client

    response = client.post(
        "/api/events/not-an-integer/book",
        json={"tickets": 2},
        headers=auth_headers(user_id),
    )

    assert response.status_code == 422

    with session_factory() as session:
        assert session.get(Event, event_id).seats_available == 50
        assert session.scalar(select(func.count()).select_from(Booking)) == 0
