"""Model extraction contract and agent-facing routing information."""

from datetime import date
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

Intent = Literal[
    "check_clubhouse_availability", "book_clubhouse", "cancel_clubhouse_booking",
    "get_booking_details", "raise_complaint", "get_complaint_status",
    "get_pending_dues", "get_payment_history", "ambiguous", "unsupported",
    "save_memory", "update_memory", "delete_memory", "recall_memory",
]
Language = Literal["english", "hindi", "hinglish"]
Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]
ClockTime = Annotated[str, Field(pattern=r"^(?:[01][0-9]|2[0-3]):[0-5][0-9]$")]


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Entities(Contract):
    booking_date: date | None = None
    start_time: ClockTime | None = None
    end_time: ClockTime | None = None
    time_of_day: Text | None = None
    booking_id: Text | None = None
    complaint_id: Text | None = None
    category: Text | None = None
    description: Text | None = None
    priority: Literal["low", "medium", "high"] | None = None
    fact: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)] | None = None
    memory_id: int | None = Field(default=None, gt=0)

    @model_validator(mode="after")
    def validate_interval(self):
        if self.start_time and self.end_time and self.end_time <= self.start_time:
            raise ValueError("end_time must follow start_time on the booking date")
        return self


class Extraction(Contract):
    intent: Intent
    language: Language
    entities: Entities
    resident_id: Text | None = None
    confidence: float | None = Field(default=None, ge=0, le=1)
    clarification_question: Text | None = None


class ParsedIntent(Extraction):
    missing_fields: list[str]
    requires_confirmation: bool
    next_action: Literal["clarify", "confirm", "route", "unsupported"]
    total_tokens: int | None = None
