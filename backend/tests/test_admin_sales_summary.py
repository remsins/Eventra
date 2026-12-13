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
from app.routers.events import router as events_router
from app.tokens import create_access_token


JWT_SECRET = "test-secret-with-at-least-32-characters"


@pytest.fixture
def admin_sales_client(monkeypatch):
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
            email="sales.admin@example.com",
            password_hash="unused-test-hash",
            role="admin",
        )
        customer = User(
            email="sales.customer@example.com",
            password_hash="unused-test-hash",
            role="user",
        )
        session.add_all([admin, customer])
        session.commit()
        session.refresh(admin)
        session.refresh(customer)

        now = datetime.now(timezone.utc)
        event_a = Event(
            event_code="SALES-A",
            name="Sales Event A",
            venue="Central Arena",
            category="concert",
            starts_at=now + timedelta(days=30),
            ticket_price=Decimal("250.00"),
            seats_available=17,
        )
        event_b = Event(
            event_code="SALES-B",
            name="Sales Event B",
            venue="City Hall",
            category="conference",
            starts_at=now - timedelta(days=2),
            ticket_price=Decimal("120.00"),
            seats_available=8,
        )
        event_empty = Event(
            event_code="SALES-EMPTY",
            name="Event Without Bookings",
            venue="Open Grounds",
            category="festival",
            starts_at=now + timedelta(days=90),
            ticket_price=Decimal("50.00"),
            seats_available=100,
        )
        session.add_all([event_a, event_b, event_empty])
        session.commit()
        for event in (event_a, event_b, event_empty):
            session.refresh(event)

        session.add_all([
            Booking(
                user_id=customer.id,
                event_id=event_a.id,
                tickets=2,
                total_price=Decimal("200.00"),
                status="confirmed",
            ),
            Booking(
                user_id=customer.id,
                event_id=event_a.id,
                tickets=1,
                total_price=Decimal("100.00"),
                status="confirmed",
            ),
            Booking(
                user_id=customer.id,
                event_id=event_b.id,
                tickets=2,
                total_price=Decimal("300.00"),
                status="cancelled",
            ),
            Booking(
                user_id=customer.id,
                event_id=event_b.id,
                tickets=4,
                total_price=Decimal("480.00"),
                status="confirmed",
            ),
        ])
        session.commit()
        admin_id = admin.id
        customer_id = customer.id

    test_app = FastAPI()
    test_app.include_router(events_router)

    def override_get_db_session():
        with session_factory() as session:
            yield session

    test_app.dependency_overrides[get_db_session] = override_get_db_session

    with TestClient(test_app) as client:
        yield client, admin_id, customer_id

    test_app.dependency_overrides.clear()
    Base.metadata.drop_all(engine)
    engine.dispose()


def auth_headers(user_id: int, role: str) -> dict[str, str]:
    token = create_access_token(subject=str(user_id), role=role)
    return {"Authorization": f"Bearer {token}"}


def test_admin_sales_summary_aggregates_confirmed_sales_only(admin_sales_client):
    client, admin_id, _ = admin_sales_client

    response = client.get(
        "/api/events/admin/sales-summary",
        headers=auth_headers(admin_id, "admin"),
    )

    assert response.status_code == 200
    data = response.json()
    assert data["total_events"] == 3
    assert data["confirmed_bookings"] == 3
    assert data["cancelled_bookings"] == 1
    assert data["tickets_sold"] == 7
    assert Decimal(data["revenue"]) == Decimal("780.00")

    events = {item["event_code"]: item for item in data["events"]}
    assert events["SALES-A"]["confirmed_bookings"] == 2
    assert events["SALES-A"]["cancelled_bookings"] == 0
    assert events["SALES-A"]["tickets_sold"] == 3
    assert Decimal(events["SALES-A"]["revenue"]) == Decimal("300.00")

    assert events["SALES-B"]["confirmed_bookings"] == 1
    assert events["SALES-B"]["cancelled_bookings"] == 1
    assert events["SALES-B"]["tickets_sold"] == 4
    assert Decimal(events["SALES-B"]["revenue"]) == Decimal("480.00")


def test_admin_sales_summary_includes_events_without_bookings(admin_sales_client):
    client, admin_id, _ = admin_sales_client

    response = client.get(
        "/api/events/admin/sales-summary",
        headers=auth_headers(admin_id, "admin"),
    )

    assert response.status_code == 200
    empty_event = next(
        item for item in response.json()["events"]
        if item["event_code"] == "SALES-EMPTY"
    )
    assert empty_event["confirmed_bookings"] == 0
    assert empty_event["cancelled_bookings"] == 0
    assert empty_event["tickets_sold"] == 0
    assert Decimal(empty_event["revenue"]) == Decimal("0.00")


def test_regular_user_cannot_access_admin_sales_summary(admin_sales_client):
    client, _, customer_id = admin_sales_client

    response = client.get(
        "/api/events/admin/sales-summary",
        headers=auth_headers(customer_id, "user"),
    )

    assert response.status_code == 403


def test_admin_sales_summary_requires_authentication(admin_sales_client):
    client, _, _ = admin_sales_client

    response = client.get("/api/events/admin/sales-summary")

    assert response.status_code == 401
