from datetime import datetime, timezone
from decimal import Decimal
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import case, func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.dependencies import (
    get_current_admin_user,
    get_current_user,
    get_db_session,
)
from app.models import Booking, Event, User
from app.schemas.bookings import BookingCreateRequest, BookingResponse
from app.schemas.events import (
    AdminEventSalesItem,
    AdminSalesSummaryResponse,
    EventAddSeatsRequest,
    EventCreateRequest,
    EventPageResponse,
    EventResponse,
)


router = APIRouter(prefix="/api/events", tags=["Events"])


@router.get(
    "",
    response_model=list[EventResponse],
)
def list_events(
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_db_session),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
) -> list[Event]:
    """List upcoming events for any authenticated user, oldest first."""
    current_time = datetime.now(timezone.utc)
    statement = (
        select(Event)
        .where(Event.starts_at > current_time)
        .order_by(Event.starts_at.asc())
        .offset(skip)
        .limit(limit)
    )
    return list(session.scalars(statement).all())


@router.get(
    "/search",
    response_model=list[EventResponse],
)
def search_events(
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_db_session),
    name: str | None = Query(default=None, min_length=1, max_length=200),
    venue: str | None = Query(default=None, min_length=1, max_length=255),
    category: str | None = Query(default=None, min_length=1, max_length=50),
    start_date: datetime | None = None,
    end_date: datetime | None = None,
    min_price: Decimal | None = Query(
        default=None,
        ge=Decimal("0"),
        max_digits=10,
        decimal_places=2,
    ),
    max_price: Decimal | None = Query(
        default=None,
        ge=Decimal("0"),
        max_digits=10,
        decimal_places=2,
    ),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
) -> list[Event]:
    """Search upcoming events using optional filters and pagination."""
    if start_date is not None:
        if start_date.tzinfo is None or start_date.utcoffset() is None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="start_date must include a timezone.",
            )
        start_date = start_date.astimezone(timezone.utc)

    if end_date is not None:
        if end_date.tzinfo is None or end_date.utcoffset() is None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="end_date must include a timezone.",
            )
        end_date = end_date.astimezone(timezone.utc)

    if start_date is not None and end_date is not None and start_date > end_date:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="start_date must not be later than end_date.",
        )

    if min_price is not None and max_price is not None and min_price > max_price:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="min_price must not be greater than max_price.",
        )

    statement = select(Event).where(
        Event.starts_at > datetime.now(timezone.utc)
    )

    if name is not None:
        statement = statement.where(
            Event.name.ilike(f"%{name.strip()}%")
        )

    if venue is not None:
        statement = statement.where(
            Event.venue.ilike(f"%{venue.strip()}%")
        )

    if category is not None:
        statement = statement.where(
            func.lower(Event.category) == category.strip().lower()
        )

    if start_date is not None:
        statement = statement.where(Event.starts_at >= start_date)

    if end_date is not None:
        statement = statement.where(Event.starts_at <= end_date)

    if min_price is not None:
        statement = statement.where(Event.ticket_price >= min_price)

    if max_price is not None:
        statement = statement.where(Event.ticket_price <= max_price)

    statement = (
        statement
        .order_by(Event.starts_at.asc())
        .offset(skip)
        .limit(limit)
    )
    return list(session.scalars(statement).all())


@router.get(
    "/browse",
    response_model=EventPageResponse,
)
def browse_events(
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_db_session),
    name: str | None = Query(default=None, min_length=1, max_length=200),
    venue: str | None = Query(default=None, min_length=1, max_length=255),
    category: str | None = Query(default=None, min_length=1, max_length=50),
    start_date: datetime | None = None,
    end_date: datetime | None = None,
    min_price: Decimal | None = Query(
        default=None,
        ge=Decimal("0"),
        max_digits=10,
        decimal_places=2,
    ),
    max_price: Decimal | None = Query(
        default=None,
        ge=Decimal("0"),
        max_digits=10,
        decimal_places=2,
    ),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=9, ge=1, le=100),
    sort_by: Literal["date", "name", "price"] = Query(default="date"),
    sort_order: Literal["asc", "desc"] = Query(default="asc"),
) -> EventPageResponse:
    """Browse upcoming events with server-side filters, sorting and pagination."""
    if start_date is not None:
        if start_date.tzinfo is None or start_date.utcoffset() is None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="start_date must include a timezone.",
            )
        start_date = start_date.astimezone(timezone.utc)

    if end_date is not None:
        if end_date.tzinfo is None or end_date.utcoffset() is None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="end_date must include a timezone.",
            )
        end_date = end_date.astimezone(timezone.utc)

    if start_date is not None and end_date is not None and start_date > end_date:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="start_date must not be later than end_date.",
        )

    if min_price is not None and max_price is not None and min_price > max_price:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="min_price must not be greater than max_price.",
        )

    conditions = [Event.starts_at > datetime.now(timezone.utc)]

    if name is not None:
        conditions.append(Event.name.ilike(f"%{name.strip()}%"))
    if venue is not None:
        conditions.append(Event.venue.ilike(f"%{venue.strip()}%"))
    if category is not None:
        conditions.append(func.lower(Event.category) == category.strip().lower())
    if start_date is not None:
        conditions.append(Event.starts_at >= start_date)
    if end_date is not None:
        conditions.append(Event.starts_at <= end_date)
    if min_price is not None:
        conditions.append(Event.ticket_price >= min_price)
    if max_price is not None:
        conditions.append(Event.ticket_price <= max_price)

    total = session.scalar(
        select(func.count(Event.id)).where(*conditions)
    ) or 0

    sort_columns = {
        "date": Event.starts_at,
        "name": func.lower(Event.name),
        "price": Event.ticket_price,
    }
    sort_column = sort_columns[sort_by]
    sort_expression = sort_column.asc() if sort_order == "asc" else sort_column.desc()

    statement = (
        select(Event)
        .where(*conditions)
        .order_by(sort_expression, Event.id.asc())
        .offset(skip)
        .limit(limit)
    )
    items = list(session.scalars(statement).all())

    return EventPageResponse(
        items=items,
        total=total,
        skip=skip,
        limit=limit,
    )



@router.get(
    "/admin/sales-summary",
    response_model=AdminSalesSummaryResponse,
)
def get_admin_sales_summary(
    current_admin: User = Depends(get_current_admin_user),
    session: Session = Depends(get_db_session),
) -> AdminSalesSummaryResponse:
    """Return booking, ticket and revenue totals across all events."""
    confirmed_bookings_count = func.coalesce(
        func.sum(case((Booking.status == "confirmed", 1), else_=0)),
        0,
    ).label("confirmed_bookings")
    cancelled_bookings_count = func.coalesce(
        func.sum(case((Booking.status == "cancelled", 1), else_=0)),
        0,
    ).label("cancelled_bookings")
    confirmed_tickets = func.coalesce(
        func.sum(
            case(
                (Booking.status == "confirmed", Booking.tickets),
                else_=0,
            )
        ),
        0,
    ).label("tickets_sold")
    confirmed_revenue = func.coalesce(
        func.sum(
            case(
                (Booking.status == "confirmed", Booking.total_price),
                else_=Decimal("0.00"),
            )
        ),
        Decimal("0.00"),
    ).label("revenue")

    statement = (
        select(
            Event,
            confirmed_bookings_count,
            cancelled_bookings_count,
            confirmed_tickets,
            confirmed_revenue,
        )
        .outerjoin(Booking, Booking.event_id == Event.id)
        .group_by(Event.id)
        .order_by(Event.starts_at.desc(), Event.id.desc())
    )

    event_summaries: list[AdminEventSalesItem] = []
    for event, confirmed_count, cancelled_count, tickets_sold, revenue in session.execute(
        statement
    ):
        event_summaries.append(
            AdminEventSalesItem(
                event_id=event.id,
                event_code=event.event_code,
                name=event.name,
                starts_at=event.starts_at,
                ticket_price=event.ticket_price,
                seats_available=event.seats_available,
                confirmed_bookings=int(confirmed_count or 0),
                cancelled_bookings=int(cancelled_count or 0),
                tickets_sold=int(tickets_sold or 0),
                revenue=Decimal(str(revenue or 0)),
            )
        )

    return AdminSalesSummaryResponse(
        total_events=len(event_summaries),
        confirmed_bookings=sum(item.confirmed_bookings for item in event_summaries),
        cancelled_bookings=sum(item.cancelled_bookings for item in event_summaries),
        tickets_sold=sum(item.tickets_sold for item in event_summaries),
        revenue=sum(
            (item.revenue for item in event_summaries),
            Decimal("0.00"),
        ),
        events=event_summaries,
    )


@router.put(
    "/{event_id}",
    response_model=EventResponse,
)
def update_event(
    event_id: int,
    event_data: EventCreateRequest,
    current_admin: User = Depends(get_current_admin_user),
    session: Session = Depends(get_db_session),
) -> Event:
    """Replace an event's details when the requester is an administrator."""
    event = session.get(Event, event_id)
    if event is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Event not found.",
        )

    duplicate_event = session.scalar(
        select(Event).where(
            func.upper(Event.event_code) == event_data.event_code,
            Event.id != event_id,
        )
    )
    if duplicate_event is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An event with this event code already exists.",
        )

    for field, value in event_data.model_dump().items():
        setattr(event, field, value)

    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An event with this event code already exists.",
        ) from None

    session.refresh(event)
    return event


@router.delete(
    "/{event_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_model=None,
)
def delete_event(
    event_id: int,
    current_admin: User = Depends(get_current_admin_user),
    session: Session = Depends(get_db_session),
) -> None:
    """Delete an event when the requester has administrator privileges."""
    event = session.scalar(
        select(Event)
        .where(Event.id == event_id)
        .with_for_update()
    )
    if event is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Event not found.",
        )

    existing_booking_id = session.scalar(
        select(Booking.id)
        .where(Booking.event_id == event_id)
        .limit(1)
    )
    if existing_booking_id is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An event with existing bookings cannot be deleted.",
        )

    session.delete(event)
    session.commit()


@router.post(
    "/{event_id}/add-seats",
    response_model=EventResponse,
)
def add_event_seats(
    event_id: int,
    seats_data: EventAddSeatsRequest,
    current_admin: User = Depends(get_current_admin_user),
    session: Session = Depends(get_db_session),
) -> Event:
    """Increase an event's available seats for an administrator."""
    result = session.execute(
        update(Event)
        .where(Event.id == event_id)
        .values(seats_available=Event.seats_available + seats_data.seats)
    )

    if result.rowcount == 0:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Event not found.",
        )

    session.commit()
    updated_event = session.get(Event, event_id)
    return updated_event


@router.post(
    "/{event_id}/book",
    response_model=BookingResponse,
    status_code=status.HTTP_201_CREATED,
)
def book_event(
    event_id: int,
    booking_data: BookingCreateRequest,
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_db_session),
) -> Booking:
    """Reserve event tickets while locking inventory for this transaction."""
    event = session.scalar(
        select(Event)
        .where(Event.id == event_id)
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
            detail="This event has already started and cannot be booked.",
        )

    if event.seats_available < booking_data.tickets:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Not enough seats available.",
        )

    total_price = event.ticket_price * booking_data.tickets
    event.seats_available -= booking_data.tickets

    booking = Booking(
        user_id=current_user.id,
        event_id=event.id,
        tickets=booking_data.tickets,
        total_price=total_price,
        status="confirmed",
    )
    session.add(booking)
    session.commit()
    session.refresh(booking)
    return booking


@router.post(
    "",
    response_model=EventResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_event(
    event_data: EventCreateRequest,
    current_admin: User = Depends(get_current_admin_user),
    session: Session = Depends(get_db_session),
) -> Event:
    """Create an event when the requester has administrator privileges."""
    event_code = event_data.event_code

    existing_event = session.scalar(
        select(Event).where(func.upper(Event.event_code) == event_code)
    )
    if existing_event is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An event with this event code already exists.",
        )

    event = Event(**event_data.model_dump())
    session.add(event)

    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An event with this event code already exists.",
        ) from None

    session.refresh(event)
    return event
