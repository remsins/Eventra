from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.dependencies import get_current_admin_user, get_db_session
from app.models import Event, User
from app.schemas.events import EventCreateRequest, EventResponse


router = APIRouter(prefix="/api/events", tags=["Events"])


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
