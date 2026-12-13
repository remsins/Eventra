import os

import pytest
from sqlalchemy import text

from app.database import create_database_engine


def test_postgresql_connection_executes_query():
    database_url = os.getenv("DATABASE_URL")
    if not database_url:
        pytest.skip("Set DATABASE_URL to run the PostgreSQL integration test")

    engine = create_database_engine(database_url)

    try:
        with engine.connect() as connection:
            result = connection.execute(text("SELECT 1")).scalar_one()
    finally:
        engine.dispose()

    assert result == 1
