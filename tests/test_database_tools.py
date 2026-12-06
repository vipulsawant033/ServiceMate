import json
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta

import pytest

from database import db
from database.seed import seed_database
from llm import client, parse_intent
from tools import execute_tool
from tools._common import INDIA_TIMEZONE, validate_booking_date
from tools.booking_tools import (
    book_clubhouse,
    cancel_clubhouse_booking,
    check_clubhouse_availability,
    get_booking_details,
)
from tools.complaint_tools import get_complaint_status, raise_complaint
from tools.payment_tools import get_payment_history, get_pending_dues
from tools.resident_tools import get_resident_details


@pytest.fixture
def initialized_database(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "test_servicemate.db")
    db.initialize_database()
    seed_database()


def future_booking_date():
    return (datetime.now(INDIA_TIMEZONE).date() + timedelta(days=2)).isoformat()


def test_availability_and_booking_prevent_overlap(initialized_database):
    booking_date = future_booking_date()
    available = check_clubhouse_availability(
        "R101", booking_date, "16:00", "18:00"
    )
    assert available["success"] is True
    assert available["data"]["available"] is True

    booking = book_clubhouse(
        "R101", booking_date, "16:00", "18:00", confirmed=True
    )
    assert booking["success"] is True
    assert booking["data"]["booking_id"].startswith("CB")

    day_schedule = check_clubhouse_availability("R101", booking_date)
    assert day_schedule["success"] is True
    assert day_schedule["data"]["booked_slots"] == [
        {"start_time": "16:00", "end_time": "18:00"}
    ]

    overlapping = book_clubhouse(
        "R102", booking_date, "17:00", "19:00", confirmed=True
    )
    assert overlapping["success"] is False
    assert overlapping["error"] == "slot_unavailable"

    unavailable = check_clubhouse_availability(
        "R102", booking_date, "17:00", "19:00"
    )
    assert unavailable["success"] is True
    assert unavailable["data"]["available"] is False


def test_partial_and_contained_overlaps_are_rejected(initialized_database):
    booking_date = future_booking_date()
    booked = book_clubhouse(
        "R101", booking_date, "16:00", "20:00", confirmed=True
    )
    assert booked["success"] is True

    for start_time, end_time in (
        ("15:00", "17:00"),
        ("19:00", "21:00"),
        ("17:00", "18:00"),
    ):
        result = book_clubhouse(
            "R102", booking_date, start_time, end_time, confirmed=True
        )
        assert result["success"] is False
        assert result["error"] == "slot_unavailable"


def test_back_to_back_bookings_are_allowed(initialized_database):
    booking_date = future_booking_date()
    first = book_clubhouse(
        "R101", booking_date, "16:00", "17:00", confirmed=True
    )
    second = book_clubhouse(
        "R102", booking_date, "17:00", "18:00", confirmed=True
    )
    assert first["success"] is True
    assert second["success"] is True


def test_cancelled_booking_slot_can_be_reused(initialized_database):
    booking_date = future_booking_date()
    first = book_clubhouse(
        "R101", booking_date, "16:00", "18:00", confirmed=True
    )
    cancelled = cancel_clubhouse_booking(
        "R101", first["data"]["booking_id"], confirmed=True
    )
    replacement = book_clubhouse(
        "R102", booking_date, "16:00", "18:00", confirmed=True
    )
    assert cancelled["success"] is True
    assert replacement["success"] is True


def test_concurrent_bookings_cannot_claim_the_same_slot(initialized_database):
    booking_date = future_booking_date()

    def book(resident_id):
        return book_clubhouse(
            resident_id, booking_date, "16:00", "18:00", confirmed=True
        )

    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(executor.map(book, ("R101", "R102")))

    assert sum(result["success"] for result in results) == 1
    assert sum(result.get("error") == "slot_unavailable" for result in results) == 1


@pytest.mark.parametrize(
    "booking_date,start_time,end_time",
    [
        ("2027-1-05", "16:00", "18:00"),
        ("2027-02-30", "16:00", "18:00"),
        (future_booking_date(), "24:00", "25:00"),
        (future_booking_date(), "18:00", "16:00"),
    ],
)
def test_booking_rejects_invalid_date_or_time(
    initialized_database, booking_date, start_time, end_time
):
    result = book_clubhouse(
        "R101", booking_date, start_time, end_time, confirmed=True
    )
    assert result["success"] is False
    assert result["error"] == "validation_error"


def test_booking_rejects_past_date_but_allows_today(initialized_database):
    today = datetime.now(INDIA_TIMEZONE).date()
    past_date = (today - timedelta(days=1)).isoformat()
    result = book_clubhouse(
        "R101", past_date, "16:00", "18:00", confirmed=True
    )
    assert result["success"] is False
    assert result["error"] == "validation_error"
    assert validate_booking_date(today.isoformat()) == today.isoformat()


@pytest.mark.parametrize(
    "booking_date,start_time,end_time",
    [
        (None, "16:00", "18:00"),
        (future_booking_date(), 16, "18:00"),
        (future_booking_date(), "16:00", 18),
    ],
)
def test_booking_rejects_wrong_input_types(
    initialized_database, booking_date, start_time, end_time
):
    result = book_clubhouse(
        "R101", booking_date, start_time, end_time, confirmed=True
    )
    assert result["success"] is False
    assert result["error"] == "validation_error"


def test_availability_requires_both_times_for_slot_check(initialized_database):
    result = check_clubhouse_availability(
        "R101", future_booking_date(), "16:00"
    )
    assert result["success"] is False
    assert result["error"] == "validation_error"


def test_booking_and_cancellation_require_confirmation(initialized_database):
    booking = book_clubhouse(
        "R101", future_booking_date(), "16:00", "18:00"
    )
    assert booking["success"] is False
    assert booking["error"] == "confirmation_required"

    cancellation = cancel_clubhouse_booking("R101", "CB1001")
    assert cancellation["success"] is False
    assert cancellation["error"] == "confirmation_required"


def test_booking_details_and_cancellation_are_resident_scoped(initialized_database):
    private_booking = get_booking_details("R102", "CB1001")
    assert private_booking["success"] is False
    assert private_booking["error"] == "booking_not_found"

    unauthorized_cancel = cancel_clubhouse_booking(
        "R102", "CB1001", confirmed=True
    )
    assert unauthorized_cancel["success"] is False
    assert unauthorized_cancel["error"] == "booking_not_found"

    details = get_booking_details("R101", "CB1001")
    assert details["success"] is True
    assert details["data"]["booking_date"] == "2026-12-05"
    assert details["data"]["status"] == "confirmed"

    cancelled = cancel_clubhouse_booking("R101", "CB1001", confirmed=True)
    assert cancelled["success"] is True
    assert get_booking_details("R101", "CB1001")["data"]["status"] == "cancelled"

    missing = cancel_clubhouse_booking("R101", "unknown", confirmed=True)
    assert missing["success"] is False


def test_unknown_resident_is_rejected(initialized_database):
    result = get_pending_dues("unknown-resident")
    assert result["success"] is False
    assert result["error"] == "resident_not_found"


def test_complaint_creation_and_status_are_resident_scoped(initialized_database):
    created = raise_complaint(
        "R101", "Plumbing", "Kitchen tap is leaking", priority="high",
        confirmed=True, request_id="report-1",
    )
    assert created["success"] is True
    complaint_id = created["data"]["complaint_id"]

    status = get_complaint_status("R101", complaint_id)
    assert status["success"] is True
    assert status["data"]["status"] == "open"

    other_resident = get_complaint_status("R102", complaint_id)
    assert other_resident["success"] is False
    assert other_resident["error"] == "complaint_not_found"


def test_complaint_validates_priority_and_resident(initialized_database):
    invalid_priority = raise_complaint("R101", "Other", "Issue", "urgent")
    assert invalid_priority["success"] is False
    assert invalid_priority["error"] == "validation_error"

    unknown_resident = raise_complaint("unknown", "Other", "Issue", confirmed=True, request_id="report-1")
    assert unknown_resident["success"] is False
    assert unknown_resident["error"] == "resident_not_found"


def test_complaint_confirmation_and_concurrent_retries(initialized_database, monkeypatch):
    args = {"category": "Plumbing", "description": "Tap drips"}
    extraction = {"intent": "raise_complaint", "language": "english", "entities": args}
    monkeypatch.setattr(client, "complete", lambda _: (json.dumps(extraction), None))
    parsed = parse_intent("Report a dripping tap", {"resident_id": "R101"})
    assert parsed.next_action == "confirm" and parsed.requires_confirmation
    assert execute_tool(parsed.intent, args, "R101")["error"] == "confirmation_required"
    assert execute_tool(parsed.intent, {**args, "confirmed": True}, "R101")["error"] == "validation_error"
    with db.get_connection() as connection:
        assert connection.execute("SELECT count(*) FROM complaints WHERE description = 'Tap drips'").fetchone()[0] == 0

    confirmed = {**args, "confirmed": True, "request_id": "turn-1"}
    def file_report(resident):
        return execute_tool(parsed.intent, confirmed, resident)

    with ThreadPoolExecutor(max_workers=2) as executor:
        first, retry = executor.map(file_report, ["R101", "R101"])
    assert first["success"] and retry["success"]
    assert first["data"] == retry["data"]
    other = file_report("R102")
    assert other["data"]["complaint_id"] != first["data"]["complaint_id"]
    changed = execute_tool(parsed.intent, {**confirmed, "description": "Another leak"}, "R101")
    assert changed["error"] == "request_conflict"


def test_same_day_booking_uses_india_local_time(initialized_database, monkeypatch):
    class FixedClock(datetime):
        @classmethod
        def now(cls, tz=None):
            return datetime(2027, 1, 8, 12, 30, tzinfo=INDIA_TIMEZONE).astimezone(tz)

    monkeypatch.setattr("tools._common.datetime", FixedClock)
    for start, end in [("10:00", "11:00"), ("12:00", "13:00")]:
        assert book_clubhouse("R101", "2027-01-08", start, end, True)["error"] == "validation_error"
    assert book_clubhouse("R101", "2027-01-08", "12:31", "13:00", True)["success"]


def test_hinglish_availability_reaches_day_schedule(initialized_database, monkeypatch):
    date = future_booking_date()
    entities = {"booking_date": date, "time_of_day": "evening"}
    extraction = {"intent": "check_clubhouse_availability", "language": "hinglish", "entities": entities}
    monkeypatch.setattr(client, "complete", lambda _: (json.dumps(extraction), None))
    assert book_clubhouse("R101", date, "09:00", "10:00", True)["success"]
    parsed = parse_intent("Kal evening ke liye clubhouse available hai kya?", {"resident_id": "R101"})
    assert parsed.next_action == "route"
    args = parsed.entities.model_dump(mode="json", exclude_none=True)
    schedule = execute_tool(parsed.intent, args, "R101")
    assert schedule["success"]
    assert schedule["data"] == {"booking_date": date, "requested_time_of_day": "evening",
                                "booked_slots": [{"start_time": "09:00", "end_time": "10:00"}]}


def test_dues_history_and_resident_details_are_scoped(initialized_database):
    dues = get_pending_dues("R101")
    assert dues["success"] is True
    assert [row["payment_id"] for row in dues["data"]] == ["PAY1001"]

    history = get_payment_history("R101")
    assert history["success"] is True
    assert [row["payment_id"] for row in history["data"]] == ["PAY1001"]

    resident = get_resident_details("R101")
    assert resident["success"] is True
    assert resident["data"]["flat_number"] == "A-101"
    assert "phone" in resident["data"]

    unknown = get_resident_details("unknown")
    assert unknown["success"] is False
    assert unknown["error"] == "resident_not_found"


def test_registry_reads_only_the_trusted_residents_data(initialized_database):
    dues = execute_tool("get_pending_dues", {}, "R102")
    history = execute_tool("get_payment_history", {}, "R102")
    resident = execute_tool("get_resident_details", {}, "R102")

    assert dues["success"] is True
    assert dues["data"] == []
    assert [row["payment_id"] for row in history["data"]] == ["PAY1002"]
    assert resident["data"]["resident_id"] == "R102"
    assert resident["data"]["flat_number"] == "A-102"


def test_execute_tool_allows_only_the_nine_registered_tools(initialized_database):
    booking_date = future_booking_date()
    calls = {
        "check_clubhouse_availability": {"booking_date": booking_date},
        "book_clubhouse": {
            "booking_date": booking_date,
            "start_time": "16:00",
            "end_time": "18:00",
            "confirmed": False,
        },
        "cancel_clubhouse_booking": {"booking_id": "CB1001", "confirmed": False},
        "get_booking_details": {"booking_id": "CB1001"},
        "raise_complaint": {
            "category": "Plumbing",
            "description": "A test leak",
        },
        "get_complaint_status": {"complaint_id": "CMP1001"},
        "get_pending_dues": {},
        "get_payment_history": {},
        "get_resident_details": {},
    }

    results = {
        name: execute_tool(name, arguments, "R101")
        for name, arguments in calls.items()
    }
    assert len(results) == 9
    assert all(result.get("error") != "unknown_tool" for result in results.values())
    assert all(
        set(result) == {"success", "message", "data", "error"}
        for result in results.values()
    )


@pytest.mark.parametrize(
    "tool_name",
    ["get_pending_dues", "get_payment_history", "get_resident_details"],
)
@pytest.mark.parametrize(
    "arguments",
    [
        {"resident_id": "R101"},
        {"user_id": "R101"},
        {"details": {"tenant_id": "R101"}},
    ],
)
def test_execute_tool_rejects_identity_fields_in_arguments(
    initialized_database, tool_name, arguments
):
    result = execute_tool(tool_name, arguments, "R102")
    assert result["success"] is False
    assert result["error"] == "identity_argument_not_allowed"


def test_execute_tool_rejects_unknown_tool_and_unexpected_arguments(
    initialized_database,
):
    unknown = execute_tool("delete_resident", {}, "R101")
    unexpected = execute_tool("get_pending_dues", {"include_all": True}, "R101")
    missing = execute_tool("get_booking_details", {}, "R101")

    assert unknown["success"] is False
    assert unknown["error"] == "unknown_tool"
    assert unexpected["success"] is False
    assert unexpected["error"] == "unexpected_arguments"
    assert missing["success"] is False
    assert missing["error"] == "missing_arguments"


def test_execute_tool_rejects_wrong_argument_container(initialized_database):
    result = execute_tool("get_pending_dues", None, "R101")
    assert result["success"] is False
    assert result["error"] == "validation_error"


def test_database_errors_return_structured_failure(initialized_database, monkeypatch):
    def fail_to_connect():
        raise sqlite3.OperationalError("synthetic connection failure")

    monkeypatch.setattr("tools._common.get_connection", fail_to_connect)
    result = get_payment_history("R101")
    assert result == {
        "success": False,
        "message": "The database operation could not be completed.",
        "data": None,
        "error": "database_error",
    }


def test_locked_database_returns_structured_failure(initialized_database, monkeypatch):
    lock_connection = sqlite3.connect(db.DB_PATH, timeout=0, isolation_level=None)
    lock_connection.execute("BEGIN EXCLUSIVE")

    def connect_without_waiting():
        connection = sqlite3.connect(db.DB_PATH, timeout=0)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        return connection

    monkeypatch.setattr("tools._common.get_connection", connect_without_waiting)
    try:
        result = book_clubhouse(
            "R101", future_booking_date(), "16:00", "18:00", confirmed=True
        )
    finally:
        lock_connection.rollback()
        lock_connection.close()

    assert result["success"] is False
    assert result["error"] == "database_error"


def test_missing_table_returns_structured_failure(tmp_path, monkeypatch):
    empty_database = tmp_path / "empty.db"
    sqlite3.connect(empty_database).close()
    monkeypatch.setattr(db, "DB_PATH", empty_database)

    result = get_pending_dues("R101")

    assert result["success"] is False
    assert result["error"] == "database_error"
