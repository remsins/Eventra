from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from decimal import Decimal
import os
from threading import Barrier
from uuid import uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import delete, func, select

from app.database import create_database_engine, create_session_factory
from app.models import Booking, Event, User
from app.routers.events import router as events_router
from app.tokens import create_access_token


@pytest.fixture
def postgres_booking_app():
    database_url = os.getenv("DATABASE_URL")
    if not database_url:
        pytest.skip("Set DATABASE_URL to run PostgreSQL integration tests")

    engine = create_database_engine(database_url)
    session_factory = create_session_factory(engine)
    app = FastAPI()
    app.include_router(events_router)
    app.state.session_factory = session_factory

    try:
        yield app, session_factory
    finally:
        engine.dispose()


def test_concurrent_bookings_cannot_oversell_last_seat(
    postgres_booking_app,
    monkeypatch,
):
    """Two simultaneous requests for the final seat must not both succeed."""
    monkeypatch.setenv(
        "JWT_SECRET_KEY",
        "test-secret-with-at-least-32-characters",
    )
    app, session_factory = postgres_booking_app
    unique_id = uuid4().hex
    user_ids: list[int] = []
    event_id: int | None = None

    try:
        with session_factory() as session:
            users = [
                User(
                    email=f"concurrency.{index}.{unique_id}@example.com",
                    password_hash="unused-test-hash",
                    role="user",
                )
                for index in (1, 2)
            ]
            event = Event(
                event_code=f"CT-{unique_id[:40]}",
                name="PostgreSQL Concurrency Test",
                venue="Automated Test Venue",
                category="concert",
                starts_at=datetime.now(timezone.utc) + timedelta(days=30),
                ticket_price=Decimal("100.00"),
                seats_available=1,
            )
            session.add_all([*users, event])
            session.commit()

            for user in users:
                session.refresh(user)
            session.refresh(event)

            user_ids = [user.id for user in users]
            event_id = event.id

        tokens = [
            create_access_token(subject=str(user_id), role="user")
            for user_id in user_ids
        ]
        start_barrier = Barrier(2)

        def submit_booking(token: str):
            # Each worker has an independent HTTP client and request DB session.
            with TestClient(app) as client:
                start_barrier.wait(timeout=10)
                return client.post(
                    f"/api/events/{event_id}/book",
                    json={"tickets": 1},
                    headers={"Authorization": f"Bearer {token}"},
                )

        with ThreadPoolExecutor(max_workers=2) as executor:
            futures = [executor.submit(submit_booking, token) for token in tokens]
            responses = [future.result(timeout=30) for future in futures]

        assert sorted(response.status_code for response in responses) == [201, 409]
        conflict = next(response for response in responses if response.status_code == 409)
        assert conflict.json()["detail"] == "Not enough seats available."

        with session_factory() as session:
            remaining_seats = session.scalar(
                select(Event.seats_available).where(Event.id == event_id)
            )
            confirmed_bookings = session.scalar(
                select(func.count(Booking.id)).where(
                    Booking.event_id == event_id,
                    Booking.status == "confirmed",
                )
            )
            confirmed_tickets = session.scalar(
                select(func.coalesce(func.sum(Booking.tickets), 0)).where(
                    Booking.event_id == event_id,
                    Booking.status == "confirmed",
                )
            )

        assert remaining_seats == 0
        assert confirmed_bookings == 1
        assert confirmed_tickets == 1

    finally:
        # Delete only rows created by this test, even if an assertion fails.
        with session_factory() as session:
            if event_id is not None:
                session.execute(delete(Booking).where(Booking.event_id == event_id))
                session.execute(delete(Event).where(Event.id == event_id))
            if user_ids:
                session.execute(delete(User).where(User.id.in_(user_ids)))
            session.commit()
