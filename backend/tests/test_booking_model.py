from decimal import Decimal

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Integer, Numeric, String

from app.models import Base, Booking


def test_booking_model_registers_bookings_table():
    assert Booking.__tablename__ == "bookings"
    assert Booking.__table__.metadata is Base.metadata


def test_booking_model_has_required_booking_fields():
    columns = Booking.__table__.columns

    assert columns["id"].primary_key
    assert columns["user_id"].nullable is False
    assert columns["event_id"].nullable is False
    assert columns["tickets"].nullable is False
    assert columns["total_price"].nullable is False
    assert columns["booked_at"].nullable is False
    assert columns["status"].nullable is False


def test_booking_model_uses_expected_column_types():
    columns = Booking.__table__.columns

    assert isinstance(columns["user_id"].type, Integer)
    assert isinstance(columns["event_id"].type, Integer)
    assert isinstance(columns["tickets"].type, Integer)
    assert isinstance(columns["total_price"].type, Numeric)
    assert columns["total_price"].type.precision == 10
    assert columns["total_price"].type.scale == 2
    assert columns["total_price"].type.python_type is Decimal
    assert isinstance(columns["booked_at"].type, DateTime)
    assert columns["booked_at"].type.timezone is True
    assert isinstance(columns["status"].type, String)


def test_booking_model_references_users_and_events():
    foreign_keys = {
        (foreign_key.parent.name, foreign_key.target_fullname)
        for foreign_key in Booking.__table__.foreign_keys
    }

    assert ("user_id", "users.id") in foreign_keys
    assert ("event_id", "events.id") in foreign_keys


def test_booking_model_prevents_invalid_ticket_count_price_and_status():
    constraints = {
        constraint.name: str(constraint.sqltext)
        for constraint in Booking.__table__.constraints
        if isinstance(constraint, CheckConstraint)
    }

    assert "ck_bookings_tickets_positive" in constraints
    assert "tickets >= 1" in constraints["ck_bookings_tickets_positive"]
    assert "ck_bookings_total_price_non_negative" in constraints
    assert "total_price >= 0" in constraints["ck_bookings_total_price_non_negative"]
    assert "ck_bookings_status" in constraints
    assert "confirmed" in constraints["ck_bookings_status"]
    assert "cancelled" in constraints["ck_bookings_status"]


def test_booking_model_defaults_to_confirmed_status_and_booking_time():
    columns = Booking.__table__.columns

    assert columns["status"].default.arg == "confirmed"
    assert columns["status"].server_default is not None
    assert columns["booked_at"].server_default is not None
