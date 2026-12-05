"""Validated clubhouse booking operations."""

import sqlite3
import uuid

from tools._common import (
    Result,
    database_connection,
    failure,
    handle_database_error,
    handle_validation_error,
    required_text,
    resident_exists,
    success,
    validate_booking_interval,
    validate_booking_date,
    validate_resident_id,
)


def check_clubhouse_availability(
    resident_id: str,
    booking_date: str,
    start_time: str | None = None,
    end_time: str | None = None,
    time_of_day: str | None = None,
) -> Result:
    """Check a requested slot or list confirmed bookings for a date."""
    try:
        resident = validate_resident_id(resident_id)
        date_text = validate_booking_date(booking_date)
        if time_of_day is not None:
            time_of_day = required_text(time_of_day, "time_of_day", max_length=2000)
        if (start_time is None) != (end_time is None):
            raise ValueError("Both start_time and end_time must be provided together.")
        interval = None
        if start_time is not None and end_time is not None:
            _, start, end = validate_booking_interval(
                date_text, start_time, end_time
            )
            interval = (start, end)
        with database_connection() as connection:
            if not resident_exists(connection, resident):
                return failure("Resident not found.", "resident_not_found")
            if interval is None:
                rows = connection.execute(
                    """
                    SELECT start_time, end_time FROM bookings
                    WHERE booking_date = ? AND status = 'confirmed'
                    ORDER BY start_time, end_time
                    """,
                    (date_text,),
                ).fetchall()
                booked_slots = [dict(row) for row in rows]
                schedule = {"booking_date": date_text, "booked_slots": booked_slots}
                if time_of_day is not None:
                    schedule["requested_time_of_day"] = time_of_day
                    return success(
                        "Showing the full day's bookings. Supply start and end times to check a specific slot.",
                        schedule,
                    )
                return success(
                    "Confirmed bookings for the date retrieved.",
                    schedule,
                )
            start, end = interval
            overlap = connection.execute(
                """
                SELECT 1 FROM bookings
                WHERE booking_date = ?
                  AND status = 'confirmed'
                  AND start_time < ?
                  AND end_time > ?
                LIMIT 1
                """,
                (date_text, end, start),
            ).fetchone()
        available = overlap is None
        message = (
            "The clubhouse slot is available."
            if available
            else "The clubhouse slot is unavailable."
        )
        return success(
            message,
            {
                "booking_date": date_text,
                "start_time": start,
                "end_time": end,
                "available": available,
            },
        )
    except ValueError as error:
        return handle_validation_error(error)
    except sqlite3.Error:
        return handle_database_error()


def book_clubhouse(
    resident_id: str,
    booking_date: str,
    start_time: str,
    end_time: str,
    confirmed: bool = False,
) -> Result:
    """Create a booking only after the resident has confirmed it."""
    try:
        resident = validate_resident_id(resident_id)
        date_text, start, end = validate_booking_interval(
            booking_date, start_time, end_time
        )
        if confirmed is not True:
            return failure(
                "User confirmation is required before booking.", "confirmation_required"
            )
        booking_id = f"CB{uuid.uuid4().hex.upper()}"
        with database_connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            if not resident_exists(connection, resident):
                return failure("Resident not found.", "resident_not_found")
            overlap = connection.execute(
                """
                SELECT 1 FROM bookings
                WHERE booking_date = ?
                  AND status = 'confirmed'
                  AND start_time < ?
                  AND end_time > ?
                LIMIT 1
                """,
                (date_text, end, start),
            ).fetchone()
            if overlap is not None:
                return failure("The clubhouse slot is unavailable.", "slot_unavailable")
            connection.execute(
                """
                INSERT INTO bookings
                    (booking_id, resident_id, booking_date, start_time, end_time)
                VALUES (?, ?, ?, ?, ?)
                """,
                (booking_id, resident, date_text, start, end),
            )
        return success(
            "The clubhouse booking was created.",
            {
                "booking_id": booking_id,
                "resident_id": resident,
                "booking_date": date_text,
                "start_time": start,
                "end_time": end,
                "status": "confirmed",
            },
        )
    except ValueError as error:
        return handle_validation_error(error)
    except sqlite3.Error:
        return handle_database_error()


def cancel_clubhouse_booking(
    resident_id: str,
    booking_id: str,
    confirmed: bool = False,
) -> Result:
    """Cancel the resident's booking only after the resident confirms."""
    try:
        resident = validate_resident_id(resident_id)
        booking = required_text(booking_id, "booking_id", max_length=100)
        if confirmed is not True:
            return failure(
                "User confirmation is required before cancellation.",
                "confirmation_required",
            )
        with database_connection() as connection:
            if not resident_exists(connection, resident):
                return failure("Resident not found.", "resident_not_found")
            cursor = connection.execute(
                """
                UPDATE bookings
                SET status = 'cancelled'
                WHERE booking_id = ? AND resident_id = ? AND status = 'confirmed'
                """,
                (booking, resident),
            )
            if cursor.rowcount == 0:
                return failure(
                    "Active booking not found for this resident.", "booking_not_found"
                )
        return success("The clubhouse booking was cancelled.", {"booking_id": booking})
    except ValueError as error:
        return handle_validation_error(error)
    except sqlite3.Error:
        return handle_database_error()


def get_booking_details(resident_id: str, booking_id: str) -> Result:
    """Return booking details only when the booking belongs to the resident."""
    try:
        resident = validate_resident_id(resident_id)
        booking = required_text(booking_id, "booking_id", max_length=100)
        with database_connection() as connection:
            if not resident_exists(connection, resident):
                return failure("Resident not found.", "resident_not_found")
            row = connection.execute(
                """
                SELECT booking_id, booking_date, start_time, end_time, status, created_at
                FROM bookings
                WHERE booking_id = ? AND resident_id = ?
                """,
                (booking, resident),
            ).fetchone()
        if row is None:
            return failure("Booking not found.", "booking_not_found")
        return success("Booking details retrieved.", dict(row))
    except ValueError as error:
        return handle_validation_error(error)
    except sqlite3.Error:
        return handle_database_error()
