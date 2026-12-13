import pytest

from fastapi.testclient import TestClient

import app.main as main


class FakeEngine:
    def __init__(self):
        self.disposed = False

    def dispose(self):
        self.disposed = True


def test_lifespan_configures_and_disposes_database(monkeypatch):
    engine = FakeEngine()
    session_factory = object()

    monkeypatch.setattr(main, "get_database_url", lambda: "postgresql+psycopg://test")
    monkeypatch.setattr(main, "create_database_engine", lambda url: engine)
    monkeypatch.setattr(main, "create_session_factory", lambda value: session_factory)

    with TestClient(main.app):
        assert main.app.state.engine is engine
        assert main.app.state.session_factory is session_factory
        assert engine.disposed is False

    assert engine.disposed is True


def test_lifespan_does_not_create_engine_when_database_url_is_missing(monkeypatch):
    def raise_missing_url():
        raise RuntimeError("DATABASE_URL environment variable is required")

    monkeypatch.setattr(main, "get_database_url", raise_missing_url)

    with pytest.raises(RuntimeError, match="DATABASE_URL"):
        with TestClient(main.app):
            pass
