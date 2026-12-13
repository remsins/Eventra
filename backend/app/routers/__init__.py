from app.routers.auth import router as auth_router
from app.routers.bookings import router as bookings_router
from app.routers.events import router as events_router


__all__ = ["auth_router", "bookings_router", "events_router"]
