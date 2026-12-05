
from database.db import get_connection, initialize_database

def seed_database() -> None:
    """Insert synthetic residents, bookings, complaints, and payment records."""

    residents = [
        ("R101", "Aarav Sharma", "A-101", "9000000001"),
        ("R102", "Priya Mehta", "A-102", "9000000002"),
        ("R103", "Rahul Verma", "B-201", "9000000003"),
        ("R104", "Sneha Kapoor", "B-202", "9000000004"),
        ("R105", "Arjun Patel", "C-301", "9000000005")
    ]

    bookings = [
        ("CB1001", "R101", "2026-12-05",
         "16:00", "18:00", "confirmed"),
        ("CB1002", "R102", "2026-12-06",
         "18:00", "20:00", "confirmed")
    ]

    complaints = [
        ("CMP1001", "R101", "Plumbing",
         "Bathroom water leakage", "high", "open"),
        ("CMP1002", "R102", "Electrical",
         "Corridor light not working", "medium", "in_progress"),
        ("CMP1003", "R103", "Cleaning",
         "Garbage collection delayed", "low", "resolved")
    ]

    payments = [
        ("PAY1001", "R101", 2500, "2026-12-10", "pending", None),
        ("PAY1002", "R102", 2500, "2026-12-10", "paid", "2026-12-01"),
        ("PAY1003", "R103", 3000, "2026-12-15", "pending", None),
        ("PAY1004", "R104", 2500, "2026-12-10", "paid", "2026-11-28")
    ]

    with get_connection() as connection:

        connection.executemany("""
            INSERT OR IGNORE INTO residents
            (resident_id, name, flat_number, phone)
            VALUES (?, ?, ?, ?)
        """, residents)

        connection.executemany("""
            INSERT OR IGNORE INTO bookings
            (booking_id, resident_id, booking_date,
             start_time, end_time, status)
            VALUES (?, ?, ?, ?, ?, ?)
        """, bookings)

        connection.executemany("""
            INSERT OR IGNORE INTO complaints
            (complaint_id, resident_id, category,
             description, priority, status)
            VALUES (?, ?, ?, ?, ?, ?)
        """, complaints)

        connection.executemany("""
            INSERT OR IGNORE INTO payments
            (payment_id, resident_id, amount,
             due_date, payment_status, paid_date)
            VALUES (?, ?, ?, ?, ?, ?)
        """, payments)

    print("Synthetic data inserted successfully.")


if __name__ == "__main__":
    initialize_database()
    seed_database()
