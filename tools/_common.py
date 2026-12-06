"""Shared validation and database helpers for backend tools."""

import re
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from typing import Any, Iterator

from database.db import get_connection

Result = dict[str, Any]
INDIA_TIMEZONE = timezone(timedelta(hours=5, minutes=30))


@contextmanager
def database_connection() -> Iterator[sqlite3.Connection]:
    """Yield a managed connection that commits or rolls back and always closes."""
    connection = get_connection()
    try:
        with connection:
            yield connection
    finally:
        connection.close()


def success(message: str, data: Any = None) -> Result:
    """Build the standard successful tool response."""
    return {"success": True, "message": message, "data": data, "error": None}


def failure(message: str, error: str) -> Result:
    """Build the standard failed tool response."""
    return {"success": False, "message": message, "data": None, "error": error}


def required_text(value: Any, field: str, max_length: int = 200) -> str:
    """Return trimmed non-empty text or raise a clear validation error."""
    if not isinstance(value, str):
        raise ValueError(f"{field} must be text.")
    normalized = value.strip()
    if not normalized:
        raise ValueError(f"{field} is required.")
    if len(normalized) > max_length:
        raise ValueError(f"{field} must be at most {max_length} characters.")
    return normalized


def validate_resident_id(value: Any) -> str:
    """Validate an authenticated resident identifier supplied by the caller."""
    return required_text(value, "resident_id", max_length=100)


def resident_exists(connection: sqlite3.Connection, resident_id: str) -> bool:
    """Check that the trusted resident identifier exists."""
    return connection.execute(
        "SELECT 1 FROM residents WHERE resident_id = ?", (resident_id,)
    ).fetchone() is not None


def validate_booking_date(value: Any) -> str:
    """Validate a non-past date in strict YYYY-MM-DD format."""
    date_text = required_text(value, "booking_date", max_length=10)
    try:
        parsed_date = datetime.strptime(date_text, "%Y-%m-%d").date()
    except ValueError as exc:
        raise ValueError("booking_date must use YYYY-MM-DD format.") from exc
    if parsed_date.isoformat() != date_text:
        raise ValueError("booking_date must use YYYY-MM-DD format.")
    if parsed_date < datetime.now(INDIA_TIMEZONE).date():
        raise ValueError("booking_date cannot be in the past.")
    return date_text


def validate_time(value: Any, field: str) -> str:
    """Validate a 24-hour time in strict HH:MM format."""
    time_text = required_text(value, field, max_length=5)
    if not re.fullmatch(r"(?:[01][0-9]|2[0-3]):[0-5][0-9]", time_text):
        raise ValueError(f"{field} must use 24-hour HH:MM format.")
    return time_text


def validate_booking_interval(
    booking_date: Any, start_time: Any, end_time: Any
) -> tuple[str, str, str]:
    """Validate a date and a positive, same-day time interval."""
    date_text = validate_booking_date(booking_date)
    start = validate_time(start_time, "start_time")
    end = validate_time(end_time, "end_time")
    if end <= start:
        raise ValueError("end_time must be later than start_time.")
    begins_at = datetime.fromisoformat(f"{date_text}T{start}").replace(tzinfo=INDIA_TIMEZONE)
    if begins_at < datetime.now(INDIA_TIMEZONE):
        raise ValueError("The requested slot has already started.")
    return date_text, start, end


def handle_validation_error(error: ValueError) -> Result:
    """Convert input validation errors into the standard response shape."""
    return failure(str(error), "validation_error")


def handle_database_error() -> Result:
    """Return a consistent error response without leaking database details."""
    return failure("The database operation could not be completed.", "database_error")
