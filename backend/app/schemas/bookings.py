from pydantic import BaseModel, ConfigDict, Field


class BookingCreateRequest(BaseModel):
    """Validated input for reserving tickets for an event."""

    model_config = ConfigDict(extra="forbid")

    tickets: int = Field(ge=1, strict=True)
