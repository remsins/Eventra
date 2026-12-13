from datetime import DateTime
from decimal import Decimal

from sqlalchemy import CheckConstraint, DateTime as SQLDateTime, Integer, Numeric

from app.models import Base, Event


def test_event_model_registers_events_table():
    assert Event.__tablename__ == "events"
    assert Event.__table__.metadata is Base.metadata


def test_event_model_has_all_required_fields():
    columns = Event.__table__.columns

    assert columns["id"].primary_key
    assert columns["event_code"].nullable is False
    assert columns["event_code"].unique
    assert columns["name"].nullable is False
    assert columns["venue"].nullable is False
    assert columns["category"].nullable is False
    assert columns["starts_at"].nullable is False
    assert columns["ticket_price"].nullable is False
    assert columns["seats_available"].nullable is False


def test_event_model_uses_appropriate_date_price_and_seat_types():
    columns = Event.__table__.columns

    assert isinstance(columns["starts_at"].type, SQLDateTime)
    assert columns["starts_at"].type.timezone is True
    assert isinstance(columns["ticket_price"].type, Numeric)
    assert columns["ticket_price"].type.precision == 10
    assert columns["ticket_price"].type.scale == 2
    assert isinstance(columns["seats_available"].type, Integer)


def test_event_model_prevents_negative_price_and_seat_counts():
    constraints = {
        constraint.name: str(constraint.sqltext)
        for constraint in Event.__table__.constraints
        if isinstance(constraint, CheckConstraint)
    }

    assert "ck_events_ticket_price_non_negative" in constraints
    assert "ticket_price >= 0" in constraints["ck_events_ticket_price_non_negative"]
    assert "ck_events_seats_available_non_negative" in constraints
    assert "seats_available >= 0" in constraints["ck_events_seats_available_non_negative"]


def test_event_model_tracks_creation_time():
    created_at = Event.__table__.columns["created_at"]

    assert created_at.nullable is False
    assert created_at.server_default is not None


def test_event_price_annotation_uses_decimal():
    assert Event.__annotations__["ticket_price"] == "Mapped[Decimal]"
