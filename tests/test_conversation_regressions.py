"""Exercise the real parser, orchestration and database at their boundaries."""

import importlib
import json
import subprocess
import sys

import pytest

from agent import react_agent
from database import db
from database.seed import seed_database
from llm import client
from memory.long_term import retrieve_memory
from memory.short_term import get_state, save_state


@pytest.fixture
def conversation(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "conversation.db")
    db.initialize_database()
    seed_database()


def model_reply(monkeypatch, intent, entities, question=None):
    response = {"intent": intent, "language": "english", "entities": entities,
                "clarification_question": question}
    monkeypatch.setattr(client, "complete", lambda messages: (json.dumps(response), 10))


def test_real_dates_survive_confirmation_and_restart(conversation, monkeypatch):
    model_reply(monkeypatch, "book_clubhouse", {
        "booking_date": "2030-01-20", "start_time": "16:00", "end_time": "18:00", "time_of_day": "evening",
    })
    assert react_agent.process_message("Book 20 January, 4 to 6", "R101")["status"] == "pending_confirmation"
    assert get_state("R101")["pending_confirmation"]["arguments"]["booking_date"] == "2030-01-20"
    importlib.reload(react_agent)
    result = react_agent.process_message("yes", "R101")
    assert result["status"] == "success"
    assert result["data"]["booking_date"] == "2030-01-20"
    tools = get_state("R101")["observations"]
    assert any(observation.get("data", {}).get("available") is True for observation in tools)
    assert get_state("R101")["turns"][-1]["role"] == "assistant"


def test_follow_up_carries_known_entities_to_real_parser(conversation, monkeypatch):
    model_reply(monkeypatch, "book_clubhouse", {"booking_date": "2030-01-20"})
    assert react_agent.process_message("Book 20 January", "R101")["status"] == "needs_clarification"
    contexts = []

    def reply(messages):
        contexts.append(json.loads(messages[1]["content"])["context"])
        return json.dumps({"intent": "book_clubhouse", "language": "english",
                           "entities": {"start_time": "16:00", "end_time": "18:00"}}), 10

    monkeypatch.setattr(client, "complete", reply)
    result = react_agent.process_message("4 to 6 pm", "R101")
    assert result["status"] == "pending_confirmation"
    assert result["data"]["booking_date"] == "2030-01-20"
    assert contexts[0]["pending_request"]["entities"]["booking_date"] == "2030-01-20"
    assert contexts[0]["turns"][-1]["content"] == "4 to 6 pm"


def test_preferences_require_consent_and_forget_clears_copies(conversation, monkeypatch):
    model_reply(monkeypatch, "save_memory", {"fact": "Prefer evening slots", "category": "booking"})
    assert react_agent.process_message("Remember my evening preference", "R101")["pending_confirmation"]
    assert retrieve_memory("R101") == []
    assert react_agent.process_message("yes", "R101")["status"] == "success"
    memory = retrieve_memory("R101")[0]
    assert retrieve_memory("R102") == []
    restarted = subprocess.run([
        sys.executable, "-c",
        "import sys; from pathlib import Path; from database import db; "
        "from memory.long_term import retrieve_memory; db.DB_PATH = Path(sys.argv[1]); "
        "print(retrieve_memory('R101')[0]['fact'])",
        str(db.DB_PATH),
    ], capture_output=True, text=True, check=True)
    assert restarted.stdout.strip() == memory["fact"]
    importlib.reload(react_agent)
    contexts = []

    def recall(messages):
        contexts.append(json.loads(messages[1]["content"])["context"])
        return json.dumps({"intent": "recall_memory", "language": "english", "entities": {}}), 10

    monkeypatch.setattr(client, "complete", recall)
    assert react_agent.process_message("What do you remember?", "R101")["data"][0]["fact"] == memory["fact"]
    assert contexts[0]["memories"][0]["memory_id"] == memory["memory_id"]

    model_reply(monkeypatch, "update_memory", {"memory_id": memory["memory_id"], "fact": "Prefer mornings"})
    react_agent.process_message("Change my preference", "R101")
    react_agent.process_message("yes", "R101")
    assert retrieve_memory("R101")[0]["fact"] == "Prefer mornings"
    assert "evening" not in json.dumps(get_state("R101"))

    model_reply(monkeypatch, "delete_memory", {"memory_id": memory["memory_id"]})
    react_agent.process_message("Forget it", "R101")
    forgotten = react_agent.process_message("yes", "R101")
    assert forgotten["status"] == "success" and forgotten["reset_history"]
    assert retrieve_memory("R101") == []
    assert "Prefer mornings" not in json.dumps(get_state("R101"))


def test_booking_plan_stops_on_unavailability(conversation, monkeypatch):
    model_reply(monkeypatch, "book_clubhouse", {
        "booking_date": "2030-01-20", "start_time": "16:00", "end_time": "18:00",
    })
    react_agent.process_message("Book", "R101")
    calls = []

    def unavailable(name, args, resident):
        calls.append(name)
        return {"success": True, "data": {"available": False}, "message": "Unavailable"}

    monkeypatch.setattr(react_agent, "execute_registered_tool", unavailable)
    result = react_agent.process_message("yes", "R101")
    assert result["status"] == "error"
    assert calls == ["check_clubhouse_availability"]
    assert "choose another time" in result["message"]


def test_failed_complaint_can_retry_same_request(conversation, monkeypatch):
    model_reply(monkeypatch, "raise_complaint", {"category": "Plumbing", "description": "Tap drips"})
    react_agent.process_message("Report leak", "R101")
    request_id = get_state("R101")["pending_confirmation"]["arguments"]["request_id"]
    execute = react_agent.execute_registered_tool
    monkeypatch.setattr(react_agent, "execute_registered_tool",
                        lambda *args: {"success": False, "error": "database_error", "message": "Unavailable"})
    assert react_agent.process_message("yes", "R101")["status"] == "error"
    assert get_state("R101")["pending_confirmation"]["arguments"]["request_id"] == request_id
    monkeypatch.setattr(react_agent, "execute_registered_tool", execute)
    assert react_agent.process_message("yes", "R101")["status"] == "success"


def test_new_request_clears_old_confirmation(conversation, monkeypatch):
    model_reply(monkeypatch, "raise_complaint", {"category": "Plumbing", "description": "Tap drips"})
    react_agent.process_message("Report leak", "R101")
    model_reply(monkeypatch, "get_pending_dues", {})
    react_agent.process_message("Show dues instead", "R101")
    assert "pending_confirmation" not in get_state("R101")


def test_timed_out_write_is_not_resubmitted_on_yes(conversation, monkeypatch):
    model_reply(monkeypatch, "raise_complaint", {"category": "Plumbing", "description": "Tap drips"})
    react_agent.process_message("Report leak", "R101")
    calls = []
    def timeout(*args):
        calls.append(args)
        return {"success": False, "message": "Check status before retrying.", "error": "tool_timeout"}
    monkeypatch.setattr(react_agent, "execute_registered_tool", timeout)
    assert react_agent.process_message("yes", "R101")["status"] == "error"
    assert react_agent.process_message("yes", "R101")["status"] == "error"
    assert len(calls) == 1


@pytest.mark.parametrize("legacy_pending", [False, True])
def test_cancellation_discards_booking_context(conversation, monkeypatch, legacy_pending):
    entities = {"booking_id": "CB1001", "booking_date": "2026-12-05",
                "start_time": "16:00", "end_time": "18:00", "time_of_day": "evening"}
    if legacy_pending:
        save_state("R101", {"pending_confirmation": {
            "tool_name": "cancel_clubhouse_booking", "arguments": entities}})
    else:
        model_reply(monkeypatch, "cancel_clubhouse_booking", entities)
        pending = react_agent.process_message("Cancel that booking", "R101")
        assert pending["status"] == "pending_confirmation"
        assert pending["data"] == {"booking_id": "CB1001"}
    confirmed = react_agent.process_message("yes", "R101")
    assert confirmed["status"] == "success"
    with db.get_connection() as connection:
        status = connection.execute("SELECT status FROM bookings WHERE booking_id = 'CB1001'").fetchone()[0]
    assert status == "cancelled"


def test_dues_ignores_unrelated_booking_entities(conversation, monkeypatch):
    model_reply(monkeypatch, "get_pending_dues", {"booking_date": "2030-01-20", "booking_id": "CB1001"})
    result = react_agent.process_message("Now show my dues", "R101")
    assert result["status"] == "success"
    assert result["data"][0]["payment_id"] == "PAY1001"
