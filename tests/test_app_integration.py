
"""End-to-end integration tests for the ServiceMate conversational agent."""

from datetime import datetime, timedelta
from types import SimpleNamespace

import pytest

from agent import react_agent
from database import db
from database.seed import seed_database
from tools._common import INDIA_TIMEZONE


@pytest.fixture
def integration_database(tmp_path, monkeypatch):
    """Create an isolated, seeded database for each integration test."""

    monkeypatch.setattr(
        db, "DB_PATH", tmp_path / "integration_test.db"
    )

    db.initialize_database()
    seed_database()

    return db.DB_PATH


def parsed_intent(intent, entities=None):
    """Create a parser result matching the agent's expected interface."""

    entities = entities or {}

    return SimpleNamespace(
        intent=intent,
        next_action="route",
        missing_fields=[],
        clarification_question=None,
        entities=SimpleNamespace(
            model_dump=lambda **kwargs: entities.copy()
        ),
    )


def future_date():
    return (
        datetime.now(INDIA_TIMEZONE).date()
        + timedelta(days=2)
    ).isoformat()


def test_agent_retrieves_pending_dues(
    integration_database, monkeypatch
):
    monkeypatch.setattr(
        react_agent,
        "parse_intent",
        lambda *args, **kwargs: parsed_intent("get_pending_dues"),
    )

    result = react_agent.process_message(
        "Show my pending dues", "R101"
    )

    assert result["status"] == "success"
    assert isinstance(result["data"], list)
    assert result["data"]
    assert result["data"][0]["payment_id"] == "PAY1001"


def test_agent_retrieves_payment_history(
    integration_database, monkeypatch
):
    monkeypatch.setattr(
        react_agent,
        "parse_intent",
        lambda *args, **kwargs: parsed_intent("get_payment_history"),
    )

    result = react_agent.process_message(
        "Show my payment history", "R101"
    )

    assert result["status"] == "success"
    assert isinstance(result["data"], list)
    assert result["data"]
    assert result["data"][0]["payment_id"] == "PAY1001"


def test_agent_checks_clubhouse_availability(
    integration_database, monkeypatch
):
    booking_date = future_date()

    monkeypatch.setattr(
        react_agent,
        "parse_intent",
        lambda *args, **kwargs: parsed_intent(
            "check_clubhouse_availability",
            {
                "booking_date": booking_date,
                "start_time": "16:00",
                "end_time": "18:00",
            },
        ),
    )

    result = react_agent.process_message(
        "Check clubhouse availability", "R101"
    )

    assert result["status"] == "success"
    assert result["data"]["available"] is True


def test_booking_requires_confirmation_and_executes(
    integration_database, monkeypatch
):
    booking_date = future_date()

    monkeypatch.setattr(
        react_agent,
        "parse_intent",
        lambda *args, **kwargs: parsed_intent(
            "book_clubhouse",
            {
                "booking_date": booking_date,
                "start_time": "16:00",
                "end_time": "18:00",
            },
        ),
    )

    # Initial request must only ask for confirmation.
    pending = react_agent.process_message(
        "Book clubhouse for 4 PM", "R101"
    )

    assert pending["status"] == "pending_confirmation"
    assert pending["pending_confirmation"] is True

    with db.get_connection() as connection:
        before = connection.execute(
            "SELECT COUNT(*) FROM bookings WHERE resident_id = ?",
            ("R101",),
        ).fetchone()[0]

    # Confirm the pending action.
    confirmed = react_agent.process_message("yes", "R101")

    assert confirmed["status"] == "success"
    assert confirmed["data"]["booking_id"].startswith("CB")

    with db.get_connection() as connection:
        after = connection.execute(
            "SELECT COUNT(*) FROM bookings WHERE resident_id = ?",
            ("R101",),
        ).fetchone()[0]

    assert after == before + 1


def test_booking_rejection_does_not_create_booking(
    integration_database, monkeypatch
):
    booking_date = future_date()

    monkeypatch.setattr(
        react_agent,
        "parse_intent",
        lambda *args, **kwargs: parsed_intent(
            "book_clubhouse",
            {
                "booking_date": booking_date,
                "start_time": "16:00",
                "end_time": "18:00",
            },
        ),
    )

    pending = react_agent.process_message(
        "Book clubhouse", "R101"
    )

    assert pending["pending_confirmation"] is True

    with db.get_connection() as connection:
        before = connection.execute(
            "SELECT COUNT(*) FROM bookings WHERE resident_id = ?",
            ("R101",),
        ).fetchone()[0]

    rejected = react_agent.process_message("no", "R101")

    assert rejected["status"] == "cancelled"

    with db.get_connection() as connection:
        after = connection.execute(
            "SELECT COUNT(*) FROM bookings WHERE resident_id = ?",
            ("R101",),
        ).fetchone()[0]

    assert after == before


def test_complaint_requires_confirmation_and_executes(
    integration_database, monkeypatch
):
    monkeypatch.setattr(
        react_agent,
        "parse_intent",
        lambda *args, **kwargs: parsed_intent(
            "raise_complaint",
            {
                "category": "Plumbing",
                "description": "Kitchen tap is leaking",
                "priority": "high",
            },
        ),
    )

    pending = react_agent.process_message(
        "Report a leaking kitchen tap", "R101"
    )

    assert pending["status"] == "pending_confirmation"

    with db.get_connection() as connection:
        before = connection.execute(
            "SELECT COUNT(*) FROM complaints WHERE resident_id = ?",
            ("R101",),
        ).fetchone()[0]

    confirmed = react_agent.process_message("yes", "R101")

    assert confirmed["status"] == "success"
    assert confirmed["data"]["complaint_id"]

    with db.get_connection() as connection:
        after = connection.execute(
            "SELECT COUNT(*) FROM complaints WHERE resident_id = ?",
            ("R101",),
        ).fetchone()[0]

    assert after == before + 1


def test_agent_rejects_empty_message(integration_database):
    result = react_agent.process_message("", "R101")

    assert result["status"] == "invalid_input"


def test_agent_rejects_missing_resident_identity(
    integration_database
):
    result = react_agent.process_message(
        "Show my dues", ""
    )

    assert result["status"] == "unauthorized"


def test_agent_asks_for_clarification(
    integration_database, monkeypatch
):
    clarification = SimpleNamespace(
        intent="book_clubhouse",
        next_action="clarify",
        missing_fields=["booking_date"],
        clarification_question="Which date would you like?",
        entities=SimpleNamespace(
            model_dump=lambda **kwargs: {}
        ),
    )

    monkeypatch.setattr(
        react_agent,
        "parse_intent",
        lambda *args, **kwargs: clarification,
    )

    result = react_agent.process_message(
        "Book the clubhouse", "R101"
    )

    assert result["status"] == "needs_clarification"
    assert "Which date" in result["message"]


def test_cancellation_requires_confirmation_and_executes(
    integration_database, monkeypatch
):
    from tools.booking_tools import book_clubhouse

    booking_date = future_date()

    # Create a real booking in the isolated test database.
    booking = book_clubhouse(
        "R101",
        booking_date,
        "16:00",
        "18:00",
        confirmed=True,
    )

    assert booking["success"] is True
    booking_id = booking["data"]["booking_id"]

    monkeypatch.setattr(
        react_agent,
        "parse_intent",
        lambda *args, **kwargs: parsed_intent(
            "cancel_clubhouse_booking",
            {"booking_id": booking_id},
        ),
    )

    # Cancellation must first request confirmation.
    pending = react_agent.process_message(
        f"Cancel booking {booking_id}", "R101"
    )

    assert pending["status"] == "pending_confirmation"

    with db.get_connection() as connection:
        before = connection.execute(
            "SELECT status FROM bookings WHERE booking_id = ?",
            (booking_id,),
        ).fetchone()["status"]

    assert before == "confirmed"

    # Confirm cancellation.
    result = react_agent.process_message("yes", "R101")

    assert result["status"] == "success"

    with db.get_connection() as connection:
        after = connection.execute(
            "SELECT status FROM bookings WHERE booking_id = ?",
            (booking_id,),
        ).fetchone()["status"]

    assert after == "cancelled"
