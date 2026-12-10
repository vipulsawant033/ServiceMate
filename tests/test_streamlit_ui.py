"""Run the real Streamlit entry point with an isolated synthetic database."""

import json
from pathlib import Path

from streamlit.testing.v1 import AppTest

from database import db
from database.seed import seed_database
from llm import client
from tools.booking_tools import book_clubhouse

APP = Path(__file__).resolve().parents[1] / "app.py"


def test_availability_schedule_is_visible(tmp_path, monkeypatch):
    import streamlit as st
    st.cache_data.clear()
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "ui.db")
    db.initialize_database()
    seed_database()
    assert book_clubhouse("R101", "2030-01-20", "16:00", "18:00", True)["success"]
    response = {"intent": "check_clubhouse_availability", "language": "hinglish",
                "entities": {"booking_date": "2030-01-20", "time_of_day": "evening"}}
    monkeypatch.setattr(client, "complete", lambda _: (json.dumps(response), 10))
    app = AppTest.from_file(str(APP), default_timeout=20).run()
    assert not app.exception
    app.chat_input[0].set_value("Kal evening clubhouse free hai?").run()
    assert not app.exception
    assert len(app.dataframe) == 1
    assert app.dataframe[0].value.iloc[0]["start_time"] == "16:00"


def test_empty_database_shows_setup_message(tmp_path, monkeypatch):
    import streamlit as st
    st.cache_data.clear()
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "empty.db")
    app = AppTest.from_file(str(APP), default_timeout=20).run()
    assert not app.exception
    assert any("initialize and seed" in error.value for error in app.error)


def test_forgetting_preference_clears_ui_history(tmp_path, monkeypatch):
    import streamlit as st
    from memory.long_term import create_memory
    st.cache_data.clear()
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "forget-ui.db")
    db.initialize_database()
    seed_database()
    memory = create_memory("R101", "Prefer evening slots", "booking", True)
    memory_id = memory["data"]["memory_id"]
    def extraction(intent, entities):
        return json.dumps({"intent": intent, "language": "english", "entities": entities}), 10
    monkeypatch.setattr(client, "complete", lambda _: extraction("recall_memory", {}))
    app = AppTest.from_file(str(APP), default_timeout=20).run()
    app.chat_input[0].set_value("What do you remember?").run()
    assert app.session_state["messages"][-1]["data"][0]["fact"] == "Prefer evening slots"
    monkeypatch.setattr(client, "complete", lambda _: extraction("delete_memory", {"memory_id": memory_id}))
    app.chat_input[0].set_value("Forget it").run()
    app.chat_input[0].set_value("yes").run()
    assert not app.exception
    assert len(app.session_state["messages"]) == 1
    assert app.session_state["messages"][0]["content"] == "Preference forgotten."
