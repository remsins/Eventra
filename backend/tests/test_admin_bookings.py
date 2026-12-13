from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.dependencies import get_db_session
from app.models import Base, Booking, Event, User
from app.routers.bookings import router as bookings_router
from app.tokens import create_access_token


JWT_SECRET = "test-secret-with-at-least-32-characters"


@pytest.fixture
def admin_bookings_client(monkeypatch):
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
        admin = User(
            email="booking-register.admin@example.com",
            password_hash="unused-test-hash",
            role="admin",
        )
        attendee_a = User(
            email="booking-register.a@example.com",
            password_hash="unused-test-hash",
        )
        attendee_b = User(
            email="booking-register.b@example.com",
            password_hash="unused-test-hash",
        )
        session.add_all([admin, attendee_a, attendee_b])
        session.commit()
        for user in (admin, attendee_a, attendee_b):
            session.refresh(user)

        now = datetime.now(timezone.utc)
        event_a = Event(
            event_code="REGISTER-A",
            name="Register Event A",
            venue="Central Arena",
            category="concert",
            starts_at=now + timedelta(days=20),
            ticket_price=Decimal("100.00"),
            seats_available=15,
        )
        event_b = Event(
            event_code="REGISTER-B",
            name="Register Event B",
            venue="City Hall",
            category="conference",
            starts_at=now + timedelta(days=50),
            ticket_price=Decimal("200.00"),
            seats_available=18,
        )
        session.add_all([event_a, event_b])
        session.commit()
        for event in (event_a, event_b):
            session.refresh(event)

        booking_old = Booking(
            user_id=attendee_a.id,
            event_id=event_a.id,
            tickets=2,
            total_price=Decimal("200.00"),
            booked_at=now - timedelta(days=2),
            status="confirmed",
        )
        booking_new = Booking(
            user_id=attendee_b.id,
            event_id=event_a.id,
            tickets=1,
            total_price=Decimal("100.00"),
            booked_at=now - timedelta(days=1),
            status="confirmed",
        )
        booking_cancelled = Booking(
            user_id=attendee_a.id,
            event_id=event_b.id,
            tickets=3,
            total_price=Decimal("600.00"),
            booked_at=now,
            status="cancelled",
        )
        session.add_all([booking_old, booking_new, booking_cancelled])
        session.commit()
        for booking in (booking_old, booking_new, booking_cancelled):
            session.refresh(booking)

        admin_id = admin.id
        attendee_id = attendee_a.id
        event_a_id = event_a.id
        booking_ids = {
            "old": booking_old.id,
            "new": booking_new.id,
            "cancelled": booking_cancelled.id,
        }

    test_app = FastAPI()
    test_app.include_router(bookings_router)

    def override_get_db_session():
        with session_factory() as session:
            yield session

    test_app.dependency_overrides[get_db_session] = override_get_db_session

    with TestClient(test_app) as client:
        yield client, admin_id, attendee_id, event_a_id, booking_ids

    test_app.dependency_overrides.clear()
    Base.metadata.drop_all(engine)
    engine.dispose()


def auth_headers(user_id: int, role: str) -> dict[str, str]:
    token = create_access_token(subject=str(user_id), role=role)
    return {"Authorization": f"Bearer {token}"}


def test_admin_can_view_all_bookings_with_attendee_and_event_details(
    admin_bookings_client,
):
    client, admin_id, _, _, booking_ids = admin_bookings_client

    response = client.get(
        "/api/bookings/admin",
        headers=auth_headers(admin_id, "admin"),
    )

    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 3
    assert [item["id"] for item in data["items"]] == [
        booking_ids["cancelled"],
        booking_ids["new"],
        booking_ids["old"],
    ]

    latest = data["items"][0]
    assert latest["attendee_email"] == "booking-register.a@example.com"
    assert latest["event_code"] == "REGISTER-B"
    assert latest["event_name"] == "Register Event B"
    assert latest["tickets"] == 3
    assert Decimal(latest["total_price"]) == Decimal("600.00")
    assert latest["status"] == "cancelled"


def test_admin_booking_register_filters_by_status_and_event(
    admin_bookings_client,
):
    client, admin_id, _, event_a_id, booking_ids = admin_bookings_client

    response = client.get(
        "/api/bookings/admin",
        params={
            "booking_status": "confirmed",
            "event_id": event_a_id,
        },
        headers=auth_headers(admin_id, "admin"),
    )

    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 2
    assert {item["id"] for item in data["items"]} == {
        booking_ids["old"],
        booking_ids["new"],
    }
    assert {item["status"] for item in data["items"]} == {"confirmed"}


def test_admin_booking_register_paginates_and_returns_total(
    admin_bookings_client,
):
    client, admin_id, _, _, booking_ids = admin_bookings_client

    response = client.get(
        "/api/bookings/admin",
        params={"skip": 1, "limit": 1},
        headers=auth_headers(admin_id, "admin"),
    )

    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 3
    assert data["skip"] == 1
    assert data["limit"] == 1
    assert [item["id"] for item in data["items"]] == [booking_ids["new"]]


def test_regular_user_cannot_view_admin_booking_register(admin_bookings_client):
    client, _, attendee_id, *_ = admin_bookings_client

    response = client.get(
        "/api/bookings/admin",
        headers=auth_headers(attendee_id, "user"),
    )

    assert response.status_code == 403


def test_admin_booking_register_requires_authentication(admin_bookings_client):
    client, *_ = admin_bookings_client

    response = client.get("/api/bookings/admin")

    assert response.status_code == 401


@pytest.mark.parametrize(
    "params",
    [
        {"booking_status": "pending"},
        {"event_id": 0},
        {"skip": -1},
        {"limit": 0},
        {"limit": 101},
    ],
)
def test_admin_booking_register_rejects_invalid_filters_and_pages(
    admin_bookings_client, params
):
    client, admin_id, *_ = admin_bookings_client

    response = client.get(
        "/api/bookings/admin",
        params=params,
        headers=auth_headers(admin_id, "admin"),
    )

    assert response.status_code == 422
