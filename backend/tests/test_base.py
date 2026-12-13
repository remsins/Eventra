from sqlalchemy.orm import DeclarativeBase

from app.models import Base


def test_base_is_sqlalchemy_declarative_base():
    assert issubclass(Base, DeclarativeBase)


def test_base_exposes_shared_metadata():
    assert Base.metadata is not None
    assert Base.metadata.tables == {}
