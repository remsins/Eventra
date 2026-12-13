from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.dependencies import get_current_user, get_db_session
from app.models import Booking, User
from app.schemas.bookings import BookingResponse


router = APIRouter(prefix="/api/bookings", tags=["Bookings"])


@router.get(
    "/me",
    response_model=list[BookingResponse],
)
def get_my_bookings(
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_db_session),
) -> list[Booking]:
    """Return the authenticated user's booking history, newest first."""
    statement = (
        select(Booking)
        .where(Booking.user_id == current_user.id)
        .order_by(Booking.booked_at.desc(), Booking.id.desc())
    )
    return list(session.scalars(statement).all())
