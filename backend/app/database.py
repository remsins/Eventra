import os

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker


POSTGRESQL_DRIVER_PREFIX = "postgresql+psycopg://"


def get_database_url() -> str:
    """Return the configured PostgreSQL connection URL."""
    database_url = os.getenv("DATABASE_URL")

    if not database_url:
        raise RuntimeError("DATABASE_URL environment variable is required")

    if not database_url.startswith(POSTGRESQL_DRIVER_PREFIX):
        raise ValueError("DATABASE_URL must use the PostgreSQL Psycopg driver")

    return database_url


def create_database_engine(database_url: str) -> Engine:
    """Create a SQLAlchemy engine with connection health checks enabled."""
    if not database_url.startswith(POSTGRESQL_DRIVER_PREFIX):
        raise ValueError("Database URL must use the PostgreSQL Psycopg driver")

    return create_engine(database_url, pool_pre_ping=True)


def create_session_factory(engine: Engine) -> sessionmaker[Session]:
    """Create a reusable factory for request-scoped database sessions."""
    return sessionmaker(
        bind=engine,
        autoflush=False,
        expire_on_commit=False,
    )
