from collections.abc import Generator

from fastapi import Request
from sqlalchemy.orm import Session


def get_db_session(request: Request) -> Generator[Session, None, None]:
    """Provide one database session per request and always close it."""
    session_factory = getattr(request.app.state, "session_factory", None)

    if session_factory is None:
        raise RuntimeError("Database session_factory is not configured")

    with session_factory() as session:
        yield session
