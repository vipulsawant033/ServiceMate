
"""Database access functions for resident records."""

from database.db import get_connection


def list_residents() -> list[dict]:
    """Fetch synthetic residents for the academic demo."""

    connection = get_connection()

    try:
        rows = connection.execute(
            """
            SELECT resident_id, name, flat_number
            FROM residents
            ORDER BY name
            """
        ).fetchall()

        return [
            {
                "resident_id": row["resident_id"],
                "name": row["name"],
                "flat_number": row["flat_number"],
            }
            for row in rows
        ]

    finally:
        connection.close()
