from datetime import datetime, timezone
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.dependencies import get_current_admin_user, get_current_user, get_db_session
from app.models import Booking, Event, User
from app.schemas.bookings import (
    AdminBookingPageResponse,
    AdminBookingResponse,
    BookingResponse,
    BookingTicketResponse,
)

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



@router.get(
    "/admin",
    response_model=AdminBookingPageResponse,
)
def list_all_bookings_for_admin(
    current_admin: User = Depends(get_current_admin_user),
    session: Session = Depends(get_db_session),
    booking_status: Literal["confirmed", "cancelled"] | None = Query(default=None),
    event_id: int | None = Query(default=None, ge=1),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=10, ge=1, le=100),
) -> AdminBookingPageResponse:
    """Return a filtered, paginated register of all event bookings."""
    conditions = []
    if booking_status is not None:
        conditions.append(Booking.status == booking_status)
    if event_id is not None:
        conditions.append(Booking.event_id == event_id)

    total = session.scalar(
        select(func.count(Booking.id))
        .join(User, User.id == Booking.user_id)
        .join(Event, Event.id == Booking.event_id)
        .where(*conditions)
    ) or 0

    rows = session.execute(
        select(
            Booking,
            User.email,
            Event.event_code,
            Event.name,
            Event.starts_at,
        )
        .join(User, User.id == Booking.user_id)
        .join(Event, Event.id == Booking.event_id)
        .where(*conditions)
        .order_by(Booking.booked_at.desc(), Booking.id.desc())
        .offset(skip)
        .limit(limit)
    ).all()

    items = [
        AdminBookingResponse(
            id=booking.id,
            attendee_email=email,
            event_id=booking.event_id,
            event_code=event_code,
            event_name=event_name,
            event_starts_at=event_starts_at,
            tickets=booking.tickets,
            total_price=booking.total_price,
            booked_at=booking.booked_at,
            status=booking.status,
        )
        for booking, email, event_code, event_name, event_starts_at in rows
    ]

    return AdminBookingPageResponse(
        items=items,
        total=total,
        skip=skip,
        limit=limit,
    )


@router.get(
    "/{booking_id}/ticket",
    response_model=BookingTicketResponse,
)
def get_booking_ticket(
    booking_id: int,
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_db_session),
) -> BookingTicketResponse:
    """Return ticket details for an owned, confirmed booking."""
    result = session.execute(
        select(Booking, Event)
        .join(Event, Event.id == Booking.event_id)
        .where(Booking.id == booking_id)
    ).one_or_none()

    if result is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Booking not found.",
        )

    booking, event = result
    if booking.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You can only view tickets for your own bookings.",
        )

    if booking.status != "confirmed":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cancelled bookings do not have a printable ticket.",
        )

    return BookingTicketResponse(booking=booking, event=event)


@router.post(
    "/{booking_id}/cancel",
    response_model=BookingResponse,
)
def cancel_booking(
    booking_id: int,
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_db_session),
) -> Booking:
    """Cancel an owned booking and restore its seats in one transaction."""
    booking = session.scalar(
        select(Booking)
        .where(Booking.id == booking_id)
        .with_for_update()
    )
    if booking is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Booking not found.",
        )

    if booking.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You can only cancel your own bookings.",
        )

    if booking.status == "cancelled":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Booking has already been cancelled.",
        )

    event = session.scalar(
        select(Event)
        .where(Event.id == booking.event_id)
        .with_for_update()
    )
    if event is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Event not found.",
        )

    event_starts_at = event.starts_at
    if event_starts_at.tzinfo is None or event_starts_at.utcoffset() is None:
        event_starts_at = event_starts_at.replace(tzinfo=timezone.utc)
    else:
        event_starts_at = event_starts_at.astimezone(timezone.utc)

    if event_starts_at <= datetime.now(timezone.utc):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This event has already started.",
        )

    booking.status = "cancelled"
    event.seats_available += booking.tickets

    session.commit()
    session.refresh(booking)
    return booking
