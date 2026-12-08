"""Focused orchestration tests using mocked NLP and tool execution."""

from types import SimpleNamespace

import pytest

from agent import react_agent


@pytest.fixture(autouse=True)
def isolated_database(tmp_path, monkeypatch):
    from database import db
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "agent-test.db")
    db.initialize_database()
    connection = db.get_connection()
    connection.execute(
        "INSERT INTO residents (resident_id, name, flat_number, phone) VALUES (?, ?, ?, ?)",
        ("R101", "Test Resident", "A-101", "0000000000"),
    )
    connection.commit()
    connection.close()


def _parsed(intent="get_pending_dues", action="route", missing=None, question=None):
    return SimpleNamespace(
        intent=intent, next_action=action, missing_fields=missing or [],
        clarification_question=question,
        entities=SimpleNamespace(model_dump=lambda **kwargs: {}),
    )


def test_routes_allowlisted_tool(monkeypatch):
    monkeypatch.setattr(react_agent, "parse_intent", lambda *a, **k: _parsed())
    monkeypatch.setattr(react_agent, "execute_registered_tool", lambda *a: {
        "success": True, "message": "Dues retrieved", "data": [], "error": None
    })
    result = react_agent.process_message("Show my dues", "R101")
    assert result["status"] == "success"
    assert result["message"] == "Dues retrieved"


def test_unknown_intent_is_not_executed(monkeypatch):
    monkeypatch.setattr(react_agent, "parse_intent", lambda *a, **k: _parsed("unknown"))
    called = []
    monkeypatch.setattr(react_agent, "execute_registered_tool", lambda *a: called.append(a))
    result = react_agent.process_message("do something", "R101")
    assert result["status"] == "unsupported"
    assert called == []


def test_missing_fields_asks_clarification(monkeypatch):
    monkeypatch.setattr(react_agent, "parse_intent", lambda *a, **k: _parsed(
        "book_clubhouse", "clarify", ["booking_date"], "Which date?"))
    result = react_agent.process_message("Book clubhouse", "R101")
    assert result["status"] == "needs_clarification"
    assert result["message"] == "Which date?"


def test_tool_failure_is_not_reported_as_success(monkeypatch):
    monkeypatch.setattr(react_agent, "parse_intent", lambda *a, **k: _parsed())
    monkeypatch.setattr(react_agent, "execute_registered_tool", lambda *a: {
        "success": False, "message": "Database unavailable", "data": None, "error": "database_error"
    })
    result = react_agent.process_message("Show my dues", "R101")
    assert result["status"] == "error"
    assert result["message"] == "Database unavailable"


def test_booking_requires_confirmation_before_execution(monkeypatch):
    entities = SimpleNamespace(model_dump=lambda **kwargs: {
        "booking_date": "2027-01-05", "start_time": "16:00", "end_time": "18:00"
    })
    parsed = SimpleNamespace(intent="book_clubhouse", next_action="confirm",
        missing_fields=[], clarification_question=None, entities=entities)
    monkeypatch.setattr(react_agent, "parse_intent", lambda *a, **k: parsed)
    called = []
    monkeypatch.setattr(react_agent, "execute_registered_tool", lambda *a: called.append(a))
    result = react_agent.process_message("Book clubhouse", "R101")
    assert result["pending_confirmation"] is True
    assert called == []
