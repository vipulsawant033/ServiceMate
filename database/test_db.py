
from database.db import get_connection

def test_database():

    with get_connection() as connection:

        tables = connection.execute("""
            SELECT name FROM sqlite_master
            WHERE type = 'table'
            ORDER BY name
        """).fetchall()

        print("\nDATABASE TABLES:")
        for table in tables:
            print("-", table["name"])

        print("\nRESIDENT RECORDS:")

        residents = connection.execute("""
            SELECT resident_id, name, flat_number
            FROM residents
        """).fetchall()

        for resident in residents:
            print(dict(resident))

        print("\nPENDING PAYMENTS:")

        payments = connection.execute("""
            SELECT resident_id, amount, payment_status
            FROM payments
            WHERE payment_status = 'pending'
        """).fetchall()

        for payment in payments:
            print(dict(payment))


if __name__ == "__main__":
    test_database()
