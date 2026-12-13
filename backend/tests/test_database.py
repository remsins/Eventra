import pytest

from app.database import create_database_engine, get_database_url


def test_get_database_url_reads_environment(monkeypatch):
    database_url = "postgresql+psycopg://postgres:postgres@localhost:5432/event_booking"
    monkeypatch.setenv("DATABASE_URL", database_url)

    assert get_database_url() == database_url


def test_get_database_url_requires_environment_variable(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)

    with pytest.raises(RuntimeError, match="DATABASE_URL"):
        get_database_url()


def test_get_database_url_rejects_non_postgresql_database(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "sqlite:///./test.db")

    with pytest.raises(ValueError, match="PostgreSQL"):
        get_database_url()


def test_create_database_engine_enables_connection_health_check(monkeypatch):
    from app import database

    calls = {}
    expected_engine = object()

    def fake_create_engine(url, **kwargs):
        calls["url"] = url
        calls["kwargs"] = kwargs
        return expected_engine

    monkeypatch.setattr(database, "create_engine", fake_create_engine)
    database_url = "postgresql+psycopg://postgres:postgres@localhost:5432/event_booking"

    engine = create_database_engine(database_url)

    assert engine is expected_engine
    assert calls["url"] == database_url
    assert calls["kwargs"] == {"pool_pre_ping": True}
