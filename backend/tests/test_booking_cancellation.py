from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import select, create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.dependencies import get_db_session
from app.models import Base, Booking, Event, User
from app.routers.bookings import router as bookings_router
from app.tokens import create_access_token


JWT_SECRET = "test-secret-with-at-least-32-characters"


@pytest.fixture
def cancel_booking_client(monkeypatch):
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
        owner = User(
            email="cancel.owner@example.com",
            password_hash="unused-test-hash",
            role="user",
        )
        other_user = User(
            email="cancel.other@example.com",
            password_hash="unused-test-hash",
            role="user",
        )
        future_event = Event(
            event_code="CANCEL-FUTURE",
            name="Future Cancellation Event",
            venue="Central Arena",
            category="concert",
            starts_at=datetime.now(timezone.utc) + timedelta(days=30),
            ticket_price=Decimal("200.00"),
            seats_available=45,
        )
        past_event = Event(
            event_code="CANCEL-PAST",
            name="Past Cancellation Event",
            venue="City Hall",
            category="conference",
            starts_at=datetime.now(timezone.utc) - timedelta(minutes=5),
            ticket_price=Decimal("150.00"),
            seats_available=18,
        )
        session.add_all([owner, other_user, future_event, past_event])
        session.commit()
        for item in (owner, other_user, future_event, past_event):
            session.refresh(item)

        booked_at = datetime.now(timezone.utc) - timedelta(hours=1)
        owner_booking = Booking(
            user_id=owner.id,
            event_id=future_event.id,
            tickets=2,
            total_price=Decimal("400.00"),
            booked_at=booked_at,
            status="confirmed",
        )
        other_booking = Booking(
            user_id=other_user.id,
            event_id=future_event.id,
            tickets=3,
            total_price=Decimal("600.00"),
            booked_at=booked_at,
            status="confirmed",
        )
        past_booking = Booking(
            user_id=owner.id,
            event_id=past_event.id,
            tickets=2,
            total_price=Decimal("300.00"),
            booked_at=booked_at,
            status="confirmed",
        )
        session.add_all([owner_booking, other_booking, past_booking])
        session.commit()
        for item in (owner_booking, other_booking, past_booking):
            session.refresh(item)

        owner_id = owner.id
        other_user_id = other_user.id
        owner_booking_id = owner_booking.id
        other_booking_id = other_booking.id
        past_booking_id = past_booking.id
        future_event_id = future_event.id
        past_event_id = past_event.id

    test_app = FastAPI()
    test_app.include_router(bookings_router)

    def override_get_db_session():
        with session_factory() as session:
            yield session

    test_app.dependency_overrides[get_db_session] = override_get_db_session

    with TestClient(test_app) as client:
        yield (
            client,
            session_factory,
            owner_id,
            other_user_id,
            owner_booking_id,
            other_booking_id,
            past_booking_id,
            future_event_id,
            past_event_id,
        )

    test_app.dependency_overrides.clear()
    Base.metadata.drop_all(engine)
    engine.dispose()


def auth_headers(user_id: int) -> dict[str, str]:
    token = create_access_token(subject=str(user_id), role="user")
    return {"Authorization": f"Bearer {token}"}


def test_owner_can_cancel_booking_and_restore_event_seats(
    cancel_booking_client,
):
    (
        client,
        session_factory,
        owner_id,
        _,
        booking_id,
        _,
        _,
        event_id,
        _,
    ) = cancel_booking_client

    response = client.post(
        f"/api/bookings/{booking_id}/cancel",
        headers=auth_headers(owner_id),
    )

    assert response.status_code == 200
    data = response.json()
    assert data["id"] == booking_id
    assert data["status"] == "cancelled"
    assert data["tickets"] == 2
    assert Decimal(data["total_price"]) == Decimal("400.00")

    with session_factory() as session:
        booking = session.get(Booking, booking_id)
        event = session.get(Event, event_id)

    assert booking.status == "cancelled"
    assert event.seats_available == 47


def test_cancelled_booking_remains_in_booking_history(cancel_booking_client):
    (
        client,
        session_factory,
        owner_id,
        _,
        booking_id,
        _,
        _,
        _,
        _,
    ) = cancel_booking_client

    response = client.post(
        f"/api/bookings/{booking_id}/cancel",
        headers=auth_headers(owner_id),
    )

    assert response.status_code == 200

    with session_factory() as session:
        booking = session.get(Booking, booking_id)

    assert booking is not None
    assert booking.status == "cancelled"


def test_non_owner_cannot_cancel_another_users_booking(cancel_booking_client):
    (
        client,
        session_factory,
        _,
        other_user_id,
        booking_id,
        _,
        _,
        event_id,
        _,
    ) = cancel_booking_client

    response = client.post(
        f"/api/bookings/{booking_id}/cancel",
        headers=auth_headers(other_user_id),
    )

    assert response.status_code == 403
    assert response.json()["detail"] == "You can only cancel your own bookings."

    with session_factory() as session:
        booking = session.get(Booking, booking_id)
        event = session.get(Event, event_id)

    assert booking.status == "confirmed"
    assert event.seats_available == 45


def test_cancellation_requires_authentication(cancel_booking_client):
    (
        client,
        session_factory,
        _,
        _,
        booking_id,
        _,
        _,
        event_id,
        _,
    ) = cancel_booking_client

    response = client.post(f"/api/bookings/{booking_id}/cancel")

    assert response.status_code == 401

    with session_factory() as session:
        assert session.get(Booking, booking_id).status == "confirmed"
        assert session.get(Event, event_id).seats_available == 45


def test_cannot_cancel_booking_after_event_has_started(cancel_booking_client):
    (
        client,
        session_factory,
        owner_id,
        _,
        _,
        _,
        past_booking_id,
        _,
        past_event_id,
    ) = cancel_booking_client

    response = client.post(
        f"/api/bookings/{past_booking_id}/cancel",
        headers=auth_headers(owner_id),
    )

    assert response.status_code == 409
    assert response.json()["detail"] == "This event has already started."

    with session_factory() as session:
        booking = session.get(Booking, past_booking_id)
        event = session.get(Event, past_event_id)

    assert booking.status == "confirmed"
    assert event.seats_available == 18


def test_booking_cannot_be_cancelled_twice(cancel_booking_client):
    (
        client,
        session_factory,
        owner_id,
        _,
        booking_id,
        _,
        _,
        event_id,
        _,
    ) = cancel_booking_client
    headers = auth_headers(owner_id)

    first_response = client.post(
        f"/api/bookings/{booking_id}/cancel",
        headers=headers,
    )
    second_response = client.post(
        f"/api/bookings/{booking_id}/cancel",
        headers=headers,
    )

    assert first_response.status_code == 200
    assert second_response.status_code == 409
    assert second_response.json()["detail"] == "Booking has already been cancelled."

    with session_factory() as session:
        assert session.get(Event, event_id).seats_available == 47


def test_cancelling_missing_booking_returns_not_found(cancel_booking_client):
    client, _, owner_id, *_ = cancel_booking_client

    response = client.post(
        "/api/bookings/99999/cancel",
        headers=auth_headers(owner_id),
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Booking not found."


def test_invalid_booking_id_returns_validation_error(cancel_booking_client):
    client, session_factory, owner_id, _, booking_id, _, _, event_id, _ = (
        cancel_booking_client
    )

    response = client.post(
        "/api/bookings/not-an-integer/cancel",
        headers=auth_headers(owner_id),
    )

    assert response.status_code == 422

    with session_factory() as session:
        assert session.get(Booking, booking_id).status == "confirmed"
        assert session.get(Event, event_id).seats_available == 45



def test_owner_can_view_ticket_for_confirmed_booking(cancel_booking_client):
    (
        client,
        _,
        owner_id,
        _,
        booking_id,
        _,
        _,
        _,
        _,
    ) = cancel_booking_client

    response = client.get(
        f"/api/bookings/{booking_id}/ticket",
        headers=auth_headers(owner_id),
    )

    assert response.status_code == 200
    data = response.json()
    assert data["booking"]["id"] == booking_id
    assert data["booking"]["status"] == "confirmed"
    assert data["booking"]["tickets"] == 2
    assert Decimal(data["booking"]["total_price"]) == Decimal("400.00")
    assert data["event"]["event_code"] == "CANCEL-FUTURE"
    assert data["event"]["name"] == "Future Cancellation Event"
    assert data["event"]["venue"] == "Central Arena"


def test_non_owner_cannot_view_another_users_ticket(cancel_booking_client):
    client, _, _, other_user_id, booking_id, *_ = cancel_booking_client

    response = client.get(
        f"/api/bookings/{booking_id}/ticket",
        headers=auth_headers(other_user_id),
    )

    assert response.status_code == 403
    assert response.json()["detail"] == (
        "You can only view tickets for your own bookings."
    )


def test_cancelled_booking_does_not_have_a_printable_ticket(
    cancel_booking_client,
):
    (
        client,
        _,
        owner_id,
        _,
        _,
        _,
        past_booking_id,
        _,
        _,
    ) = cancel_booking_client

    # Mark the future booking cancelled to verify that the endpoint refuses it.
    _, session_factory, _, _, future_booking_id, _, _, _, _ = cancel_booking_client
    cancelled_booking_id = None
    with session_factory() as session:
        booking = session.get(Booking, future_booking_id)
        booking.status = "cancelled"
        session.commit()
        cancelled_booking_id = booking.id

    response = client.get(
        f"/api/bookings/{cancelled_booking_id}/ticket",
        headers=auth_headers(owner_id),
    )

    assert response.status_code == 409
    assert response.json()["detail"] == (
        "Cancelled bookings do not have a printable ticket."
    )


def test_ticket_can_be_retrieved_for_a_past_event(cancel_booking_client):
    client, _, owner_id, _, _, _, past_booking_id, _, _ = cancel_booking_client

    response = client.get(
        f"/api/bookings/{past_booking_id}/ticket",
        headers=auth_headers(owner_id),
    )

    assert response.status_code == 200
    assert response.json()["event"]["event_code"] == "CANCEL-PAST"
    assert response.json()["booking"]["status"] == "confirmed"


def test_ticket_endpoint_requires_authentication(cancel_booking_client):
    client, _, _, _, booking_id, *_ = cancel_booking_client

    response = client.get(f"/api/bookings/{booking_id}/ticket")

    assert response.status_code == 401


def test_ticket_endpoint_returns_not_found_for_missing_booking(
    cancel_booking_client,
):
    client, _, owner_id, *_ = cancel_booking_client

    response = client.get(
        "/api/bookings/99999/ticket",
        headers=auth_headers(owner_id),
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Booking not found."
