"""Resident-scoped profile operations."""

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


def get_resident_details(resident_id: str) -> Result:
    """Return profile details for the authenticated resident only."""
    try:
        resident = validate_resident_id(resident_id)
        with database_connection() as connection:
            if not resident_exists(connection, resident):
                return failure("Resident not found.", "resident_not_found")
            row = connection.execute(
                """
                SELECT resident_id, name, flat_number, phone
                FROM residents
                WHERE resident_id = ?
                """,
                (resident,),
            ).fetchone()
        return success("Resident details retrieved.", dict(row))
    except ValueError as error:
        return handle_validation_error(error)
    except sqlite3.Error:
        return handle_database_error()
