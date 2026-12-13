from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field


class BookingCreateRequest(BaseModel):
    """Validated input for reserving tickets for an event."""

    model_config = ConfigDict(extra="forbid")

    tickets: int = Field(ge=1, strict=True)


class BookingResponse(BaseModel):
    """Booking details, including the total charged at booking time."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    event_id: int
    tickets: int
    total_price: Decimal
    booked_at: datetime
    status: str



class BookingTicketEventResponse(BaseModel):
    """Event details printed on an attendee's booking ticket."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    event_code: str
    name: str
    venue: str
    category: str
    starts_at: datetime


class BookingTicketResponse(BaseModel):
    """A confirmed booking and the event details needed to print its ticket."""

    booking: BookingResponse
    event: BookingTicketEventResponse



class AdminBookingResponse(BaseModel):
    """A booking record with attendee and event details for administrators."""

    id: int
    attendee_email: str
    event_id: int
    event_code: str
    event_name: str
    event_starts_at: datetime
    tickets: int
    total_price: Decimal
    booked_at: datetime
    status: str


class AdminBookingPageResponse(BaseModel):
    """A page of filtered booking records and the total matching count."""

    items: list[AdminBookingResponse]
    total: int = Field(ge=0)
    skip: int = Field(ge=0)
    limit: int = Field(ge=1)
