"""Validated maintenance complaint operations."""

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
    validate_resident_id,
)

VALID_PRIORITIES = {"low", "medium", "high"}


def raise_complaint(
    resident_id: str,
    category: str,
    description: str,
    priority: str = "medium",
) -> Result:
    """Create a complaint for the authenticated resident."""
    try:
        resident = validate_resident_id(resident_id)
        complaint_category = required_text(category, "category", max_length=100)
        complaint_description = required_text(
            description, "description", max_length=2000
        )
        complaint_priority = required_text(
            priority, "priority", max_length=10
        ).lower()
        if complaint_priority not in VALID_PRIORITIES:
            raise ValueError("priority must be low, medium, or high.")
        complaint_id = f"CMP{uuid.uuid4().hex.upper()}"
        with database_connection() as connection:
            if not resident_exists(connection, resident):
                return failure("Resident not found.", "resident_not_found")
            connection.execute(
                """
                INSERT INTO complaints
                    (complaint_id, resident_id, category, description, priority)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    complaint_id,
                    resident,
                    complaint_category,
                    complaint_description,
                    complaint_priority,
                ),
            )
        return success(
            "The maintenance complaint was created.",
            {
                "complaint_id": complaint_id,
                "category": complaint_category,
                "description": complaint_description,
                "priority": complaint_priority,
                "status": "open",
            },
        )
    except ValueError as error:
        return handle_validation_error(error)
    except sqlite3.Error:
        return handle_database_error()


def get_complaint_status(resident_id: str, complaint_id: str) -> Result:
    """Return complaint status only when the complaint belongs to the resident."""
    try:
        resident = validate_resident_id(resident_id)
        complaint = required_text(complaint_id, "complaint_id", max_length=100)
        with database_connection() as connection:
            if not resident_exists(connection, resident):
                return failure("Resident not found.", "resident_not_found")
            row = connection.execute(
                """
                SELECT complaint_id, category, description, priority, status, created_at
                FROM complaints
                WHERE complaint_id = ? AND resident_id = ?
                """,
                (complaint, resident),
            ).fetchone()
        if row is None:
            return failure("Complaint not found.", "complaint_not_found")
        return success("Complaint status retrieved.", dict(row))
    except ValueError as error:
        return handle_validation_error(error)
    except sqlite3.Error:
        return handle_database_error()
