from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from sqlalchemy.engine import Engine

from app.database import create_session_factory
from app.dependencies import get_db_session


def test_create_session_factory_disables_autoflush_and_expiration():
    engine = Mock(spec=Engine)

    session_factory = create_session_factory(engine)

    assert session_factory.kw["bind"] is engine
    assert session_factory.kw["autoflush"] is False
    assert session_factory.kw["expire_on_commit"] is False


def test_get_db_session_yields_and_closes_session():
    session = Mock()
    session_context = Mock()
    session_context.__enter__ = Mock(return_value=session)
    session_context.__exit__ = Mock(return_value=False)
    session_factory = Mock(return_value=session_context)
    request = SimpleNamespace(
        app=SimpleNamespace(
            state=SimpleNamespace(session_factory=session_factory)
        )
    )

    dependency = get_db_session(request)

    assert next(dependency) is session

    with pytest.raises(StopIteration):
        next(dependency)

    session_factory.assert_called_once_with()
    session_context.__exit__.assert_called_once_with(None, None, None)


def test_get_db_session_requires_application_session_factory():
    request = SimpleNamespace(app=SimpleNamespace(state=SimpleNamespace()))

    dependency = get_db_session(request)

    with pytest.raises(RuntimeError, match="session_factory"):
        next(dependency)
