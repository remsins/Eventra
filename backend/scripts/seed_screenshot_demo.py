from datetime import datetime, timedelta, timezone
from decimal import Decimal
import os

from app.database import (
    create_database_engine,
    create_session_factory,
    get_database_url,
)
from app.models import Booking, Event, User
from app.security import hash_password


DEMO_PASSWORD = os.environ["SCREENSHOT_DEMO_PASSWORD"]


def main() -> None:
    engine = create_database_engine(get_database_url())
    session_factory = create_session_factory(engine)

    try:
        now = datetime.now(timezone.utc)
        admin = User(
            email="screenshot.admin@example.com",
            password_hash=hash_password(DEMO_PASSWORD),
            role="admin",
        )
        attendee = User(
            email="screenshot.attendee@example.com",
            password_hash=hash_password(DEMO_PASSWORD),
            role="user",
        )
        events = [
            Event(
                event_code="SHOT-MUSIC-01",
                name="Indie Music Night",
                venue="The Glasshouse, Mumbai",
                category="concert",
                starts_at=now + timedelta(days=14),
                ticket_price=Decimal("850.00"),
                seats_available=118,
            ),
            Event(
                event_code="SHOT-DESIGN-01",
                name="Product & Design Summit",
                venue="Jio World Convention Centre",
                category="conference",
                starts_at=now + timedelta(days=21),
                ticket_price=Decimal("1250.00"),
                seats_available=240,
            ),
            Event(
                event_code="SHOT-COMEDY-01",
                name="Stand-up After Dark",
                venue="The Habitat, Mumbai",
                category="comedy",
                starts_at=now + timedelta(days=28),
                ticket_price=Decimal("500.00"),
                seats_available=90,
            ),
        ]

        with session_factory() as session:
            session.add_all([admin, attendee, *events])
            session.flush()
            session.add(
                Booking(
                    user_id=attendee.id,
                    event_id=events[0].id,
                    tickets=2,
                    total_price=Decimal("1700.00"),
                    status="confirmed",
                )
            )
            session.commit()

        print("Seeded disposable screenshot users, events and one booking.")
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
