from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.dependencies import (
    get_current_admin_user,
    get_current_user,
    get_db_session,
)
from app.models import Event, User
from app.schemas.events import EventCreateRequest, EventResponse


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
