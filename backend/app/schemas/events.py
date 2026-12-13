from datetime import datetime, timezone
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class EventCreateRequest(BaseModel):
    """Validated input for creating a ticketed event."""

    model_config = ConfigDict(extra="forbid")

    event_code: str = Field(min_length=1, max_length=50)
    name: str = Field(min_length=1, max_length=200)
    venue: str = Field(min_length=1, max_length=255)
    category: str = Field(min_length=1, max_length=50)
    starts_at: datetime
    ticket_price: Decimal = Field(
        ge=Decimal("0"),
        max_digits=10,
        decimal_places=2,
    )
    seats_available: int = Field(ge=0)

    @field_validator("event_code")
    @classmethod
    def normalize_event_code(cls, value: str) -> str:
        normalized = value.strip().upper()
        if not normalized:
            raise ValueError("Event code cannot be empty")
        return normalized

    @field_validator("name", "venue", "category")
    @classmethod
    def strip_required_text(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("Field cannot be empty")
        return normalized

    @field_validator("starts_at")
    @classmethod
    def require_timezone_and_normalize_to_utc(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("Event start time must include a timezone")
        return value.astimezone(timezone.utc)


class EventAddSeatsRequest(BaseModel):
    """Validated input for adding seats to an existing event."""

    model_config = ConfigDict(extra="forbid")

    seats: int = Field(gt=0, strict=True)


class EventResponse(BaseModel):
    """Public event details returned by event endpoints."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    event_code: str
    name: str
    venue: str
    category: str
    starts_at: datetime
    ticket_price: Decimal
    seats_available: int
    created_at: datetime



class EventPageResponse(BaseModel):
    """Paginated event discovery results and their total count."""

    items: list[EventResponse]
    total: int = Field(ge=0)
    skip: int = Field(ge=0)
    limit: int = Field(ge=1)



class AdminEventSalesItem(BaseModel):
    """Booking and revenue totals for one event."""

    event_id: int
    event_code: str
    name: str
    starts_at: datetime
    ticket_price: Decimal
    seats_available: int
    confirmed_bookings: int
    cancelled_bookings: int
    tickets_sold: int
    revenue: Decimal


class AdminSalesSummaryResponse(BaseModel):
    """Aggregate sales figures and the per-event breakdown for administrators."""

    total_events: int
    confirmed_bookings: int
    cancelled_bookings: int
    tickets_sold: int
    revenue: Decimal
    events: list[AdminEventSalesItem]
