
import sqlite3
from pathlib import Path

# Database location
PROJECT_ROOT = Path(__file__).resolve().parent.parent
DB_PATH = PROJECT_ROOT / "servicemate.db"

def get_connection() -> sqlite3.Connection:
    """Create a database connection."""
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def initialize_database() -> None:
    """Create all database tables."""
    schema_path = Path(__file__).with_name("schema.sql")

    with get_connection() as connection:
        schema = schema_path.read_text(encoding="utf-8")
        connection.executescript(schema)

    print("ServiceMate database initialized successfully.")


def test_connection() -> None:
    """Check whether the database is accessible."""
    with get_connection() as connection:
        result = connection.execute(
            "SELECT sqlite_version()"
        ).fetchone()

    print("SQLite version:", result[0])


if __name__ == "__main__":
    initialize_database()
    test_connection()
