
from database import db
from database.db import get_connection, initialize_database
from database.seed import seed_database


def test_database(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "test_servicemate.db")
    initialize_database()
    seed_database()
    with get_connection() as connection:
        tables = connection.execute(
            """
            SELECT name FROM sqlite_master
            WHERE type = 'table'
            ORDER BY name
            """
        ).fetchall()
        residents = connection.execute(
            "SELECT COUNT(*) FROM residents"
        ).fetchone()[0]
        pending_payments = connection.execute(
            "SELECT COUNT(*) FROM payments WHERE payment_status = 'pending'"
        ).fetchone()[0]

    table_names = {table["name"] for table in tables}
    assert {"residents", "bookings", "complaints", "payments"} <= table_names
    assert residents == 5
    assert pending_payments == 2
