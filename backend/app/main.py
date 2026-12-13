from contextlib import asynccontextmanager
from collections.abc import AsyncIterator

from fastapi import FastAPI

from app.database import (
    create_database_engine,
    create_session_factory,
    get_database_url,
)


@asynccontextmanager
async def lifespan(application: FastAPI) -> AsyncIterator[None]:
    """Initialize database resources at startup and release them at shutdown."""
    database_url = get_database_url()
    engine = create_database_engine(database_url)

    application.state.engine = engine
    application.state.session_factory = create_session_factory(engine)

    try:
        yield
    finally:
        engine.dispose()


app = FastAPI(
    title="Event Ticket Booking System API",
    version="0.1.0",
    lifespan=lifespan,
)


@app.get("/health", tags=["Health"])
def health_check() -> dict[str, str]:
    """Report whether the API process is responding."""
    return {"status": "ok"}
