from sqlalchemy.orm import DeclarativeBase

from app.models import Base, Booking, User


def test_base_is_sqlalchemy_declarative_base():
    assert issubclass(Base, DeclarativeBase)


def test_base_metadata_is_shared_with_registered_models():
    assert Base.metadata is not None
    assert User.__table__.metadata is Base.metadata
    assert Booking.__table__.metadata is Base.metadata
    assert "users" in Base.metadata.tables
    assert "bookings" in Base.metadata.tables
