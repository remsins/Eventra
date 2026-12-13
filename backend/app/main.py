from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.database import (
    create_database_engine,
    create_session_factory,
    get_database_url,
)
from app.routers import auth_router, bookings_router, events_router


@asynccontextmanager
async def lifespan(application: FastAPI) -> AsyncIterator[None]:
    """Initialize database resources at startup and release them at shutdown."""
    engine = create_database_engine(get_database_url())

    try:
        application.state.engine = engine
        application.state.session_factory = create_session_factory(engine)
        yield
    finally:
        engine.dispose()


app = FastAPI(
    title="Event Ticket Booking System API",
    version="0.1.0",
    lifespan=lifespan,
)
app.include_router(auth_router)
app.include_router(events_router)
app.include_router(bookings_router)


@app.get("/health", tags=["Health"])
def health_check() -> dict[str, str]:
    """Report whether the API process is responding."""
    return {"status": "ok"}
