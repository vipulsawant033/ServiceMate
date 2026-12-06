"""Resident-scoped dues and payment-history operations."""

import sqlite3

from tools._common import (
    Result,
    database_connection,
    failure,
    handle_database_error,
    handle_validation_error,
    resident_exists,
    success,
    validate_resident_id,
)


def get_pending_dues(resident_id: str) -> Result:
    """List pending maintenance dues for the authenticated resident."""
    try:
        resident = validate_resident_id(resident_id)
        with database_connection() as connection:
            if not resident_exists(connection, resident):
                return failure("Resident not found.", "resident_not_found")
            rows = connection.execute(
                """
                SELECT payment_id, amount, due_date, payment_status
                FROM payments
                WHERE resident_id = ? AND payment_status = 'pending'
                ORDER BY due_date, payment_id
                """,
                (resident,),
            ).fetchall()
        dues = [dict(row) for row in rows]
        return success("Pending dues retrieved.", dues)
    except ValueError as error:
        return handle_validation_error(error)
    except sqlite3.Error:
        return handle_database_error()


def get_payment_history(resident_id: str) -> Result:
    """List payment records for the authenticated resident."""
    try:
        resident = validate_resident_id(resident_id)
        with database_connection() as connection:
            if not resident_exists(connection, resident):
                return failure("Resident not found.", "resident_not_found")
            rows = connection.execute(
                """
                SELECT payment_id, amount, due_date, payment_status, paid_date
                FROM payments
                WHERE resident_id = ?
                ORDER BY due_date DESC, payment_id
                """,
                (resident,),
            ).fetchall()
        return success("Payment history retrieved.", [dict(row) for row in rows])
    except ValueError as error:
        return handle_validation_error(error)
    except sqlite3.Error:
        return handle_database_error()
