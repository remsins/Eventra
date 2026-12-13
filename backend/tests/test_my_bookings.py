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
from app.routers.bookings import router as bookings_router
from app.tokens import create_access_token


JWT_SECRET = "test-secret-with-at-least-32-characters"


@pytest.fixture
def my_bookings_client(monkeypatch):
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
            email="my.bookings.user@example.com",
            password_hash="unused-test-hash",
            role="user",
        )
        second_user = User(
            email="my.bookings.other@example.com",
            password_hash="unused-test-hash",
            role="user",
        )
        admin_user = User(
            email="my.bookings.admin@example.com",
            password_hash="unused-test-hash",
            role="admin",
        )
        empty_user = User(
            email="my.bookings.empty@example.com",
            password_hash="unused-test-hash",
            role="user",
        )
        first_event = Event(
            event_code="MY-BOOKING-1",
            name="First Booking Event",
            venue="Central Arena",
            category="concert",
            starts_at=datetime.now(timezone.utc) + timedelta(days=30),
            ticket_price=Decimal("100.00"),
            seats_available=40,
        )
        second_event = Event(
            event_code="MY-BOOKING-2",
            name="Second Booking Event",
            venue="City Hall",
            category="conference",
            starts_at=datetime.now(timezone.utc) + timedelta(days=60),
            ticket_price=Decimal("200.00"),
            seats_available=60,
        )
        session.add_all([
            regular_user,
            second_user,
            admin_user,
            empty_user,
            first_event,
            second_event,
        ])
        session.commit()
        for item in (
            regular_user,
            second_user,
            admin_user,
            empty_user,
            first_event,
            second_event,
        ):
            session.refresh(item)

        now = datetime.now(timezone.utc)
        own_confirmed_booking = Booking(
            user_id=regular_user.id,
            event_id=first_event.id,
            tickets=2,
            total_price=Decimal("200.00"),
            booked_at=now - timedelta(days=2),
            status="confirmed",
        )
        own_cancelled_booking = Booking(
            user_id=regular_user.id,
            event_id=second_event.id,
            tickets=1,
            total_price=Decimal("200.00"),
            booked_at=now - timedelta(days=1),
            status="cancelled",
        )
        other_user_booking = Booking(
            user_id=second_user.id,
            event_id=first_event.id,
            tickets=3,
            total_price=Decimal("300.00"),
            booked_at=now,
            status="confirmed",
        )
        session.add_all([
            own_confirmed_booking,
            own_cancelled_booking,
            other_user_booking,
        ])
        session.commit()
        for item in (own_confirmed_booking, own_cancelled_booking, other_user_booking):
            session.refresh(item)

        regular_user_id = regular_user.id
        second_user_id = second_user.id
        admin_user_id = admin_user.id
        empty_user_id = empty_user.id
        own_confirmed_id = own_confirmed_booking.id
        own_cancelled_id = own_cancelled_booking.id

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
            regular_user_id,
            second_user_id,
            admin_user_id,
            empty_user_id,
            own_confirmed_id,
            own_cancelled_id,
        )

    test_app.dependency_overrides.clear()
    Base.metadata.drop_all(engine)
    engine.dispose()


def auth_headers(user_id: int, role: str = "user") -> dict[str, str]:
    token = create_access_token(subject=str(user_id), role=role)
    return {"Authorization": f"Bearer {token}"}


def test_my_bookings_requires_authentication(my_bookings_client):
    client, *_ = my_bookings_client

    response = client.get("/api/bookings/me")

    assert response.status_code == 401


def test_user_receives_only_their_own_bookings(my_bookings_client):
    client, _, user_id, _, _, _, own_confirmed_id, own_cancelled_id = my_bookings_client

    response = client.get(
        "/api/bookings/me",
        headers=auth_headers(user_id),
    )

    assert response.status_code == 200
    booking_ids = [item["id"] for item in response.json()]
    assert set(booking_ids) == {own_confirmed_id, own_cancelled_id}
    assert len(booking_ids) == 2


def test_my_bookings_are_ordered_newest_first(my_bookings_client):
    client, _, user_id, _, _, _, own_confirmed_id, own_cancelled_id = my_bookings_client

    response = client.get(
        "/api/bookings/me",
        headers=auth_headers(user_id),
    )

    assert response.status_code == 200
    assert [item["id"] for item in response.json()] == [
        own_cancelled_id,
        own_confirmed_id,
    ]


def test_my_bookings_includes_confirmed_and_cancelled_records(my_bookings_client):
    client, _, user_id, _, _, _, _, _ = my_bookings_client

    response = client.get(
        "/api/bookings/me",
        headers=auth_headers(user_id),
    )

    assert response.status_code == 200
    assert {item["status"] for item in response.json()} == {
        "confirmed",
        "cancelled",
    }


def test_my_bookings_returns_booking_price_and_ticket_snapshot(my_bookings_client):
    client, _, user_id, _, _, _, own_confirmed_id, _ = my_bookings_client

    response = client.get(
        "/api/bookings/me",
        headers=auth_headers(user_id),
    )

    assert response.status_code == 200
    booking = next(
        item for item in response.json() if item["id"] == own_confirmed_id
    )
    assert booking["tickets"] == 2
    assert Decimal(booking["total_price"]) == Decimal("200.00")
    assert booking["status"] == "confirmed"
    assert booking["booked_at"] is not None


def test_admin_can_view_their_own_bookings(my_bookings_client):
    client, session_factory, _, _, admin_user_id, _, _, _, _ = my_bookings_client

    with session_factory() as session:
        admin_event = Event(
            event_code="ADMIN-MY-BOOKING",
            name="Admin Booking Event",
            venue="Admin Venue",
            category="conference",
            starts_at=datetime.now(timezone.utc) + timedelta(days=90),
            ticket_price=Decimal("150.00"),
            seats_available=10,
        )
        session.add(admin_event)
        session.commit()
        session.refresh(admin_event)
        admin_booking = Booking(
            user_id=admin_user_id,
            event_id=admin_event.id,
            tickets=1,
            total_price=Decimal("150.00"),
        )
        session.add(admin_booking)
        session.commit()
        session.refresh(admin_booking)
        admin_booking_id = admin_booking.id

    response = client.get(
        "/api/bookings/me",
        headers=auth_headers(admin_user_id, role="admin"),
    )

    assert response.status_code == 200
    assert [item["id"] for item in response.json()] == [admin_booking_id]


def test_user_with_no_bookings_receives_empty_list(my_bookings_client):
    client, _, _, _, _, empty_user_id, _, _ = my_bookings_client

    response = client.get(
        "/api/bookings/me",
        headers=auth_headers(empty_user_id),
    )

    assert response.status_code == 200
    assert response.json() == []
