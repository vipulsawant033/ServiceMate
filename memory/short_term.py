"""Persistent short-term conversation state stored in SQLite."""

import json
import sqlite3
from typing import Any

from database.db import get_connection


def get_state(resident_id: str) -> dict[str, Any]:
    """Return conversation state for exactly one authenticated resident."""
    if not isinstance(resident_id, str) or not resident_id.strip():
        raise ValueError("resident_id is required")
    connection = get_connection()
    try:
        row = connection.execute(
            "SELECT state_json FROM conversation_state WHERE resident_id = ?",
            (resident_id.strip(),),
        ).fetchone()
        if row is None:
            return {}
        value = json.loads(row["state_json"])
        return value if isinstance(value, dict) else {}
    except (sqlite3.Error, json.JSONDecodeError):
        return {}
    finally:
        connection.close()


def save_state(resident_id: str, state: dict[str, Any]) -> None:
    """Insert or replace short-term state for one resident."""
    if not isinstance(resident_id, str) or not resident_id.strip():
        raise ValueError("resident_id is required")
    if not isinstance(state, dict):
        raise ValueError("state must be a dictionary")
    payload = json.dumps(state, ensure_ascii=False, allow_nan=False)
    connection = get_connection()
    try:
        connection.execute(
            """INSERT INTO conversation_state (resident_id, state_json, updated_at)
               VALUES (?, ?, CURRENT_TIMESTAMP)
               ON CONFLICT(resident_id) DO UPDATE SET
                 state_json = excluded.state_json, updated_at = CURRENT_TIMESTAMP""",
            (resident_id.strip(), payload),
        )
        connection.commit()
    finally:
        connection.close()


def append_turn(resident_id: str, role: str, content: str, observation: dict | None = None) -> None:
    """Append a bounded conversation turn and optional tool observation."""
    state = get_state(resident_id)
    turns = state.setdefault("turns", [])
    turns.append({"role": role, "content": content[:2000]})
    state["turns"] = turns[-20:]
    if observation is not None:
        observations = state.setdefault("observations", [])
        observations.append(observation)
        state["observations"] = observations[-10:]
    save_state(resident_id, state)
