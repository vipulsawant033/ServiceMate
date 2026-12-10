"""Consent-based resident preferences in the existing memories table."""

import sqlite3
from typing import Any

from database.db import get_connection


def create_memory(resident_id: str, fact: str, category: str, consent: bool) -> dict[str, Any]:
    """Persist a preference only when the resident explicitly consents."""
    if consent is not True:
        return {"success": False, "message": "Explicit consent is required.", "data": None}
    resident_id = _required(resident_id, "resident_id", 100)
    fact = _required(fact, "fact", 500)
    category = _required(category, "category", 50)
    connection = get_connection()
    try:
        cursor = connection.execute(
            "INSERT INTO memories (resident_id, fact, category, consent_given) VALUES (?, ?, ?, 1)",
            (resident_id, fact, category),
        )
        connection.commit()
        return {"success": True, "message": "Preference saved.", "data": {"memory_id": cursor.lastrowid}}
    except sqlite3.Error:
        return {"success": False, "message": "Memory could not be saved.", "data": None}
    finally:
        connection.close()


def retrieve_memory(resident_id: str, query: str | None = None) -> list[dict[str, Any]]:
    """Retrieve consented memories belonging only to the supplied resident."""
    resident_id = _required(resident_id, "resident_id", 100)
    connection = get_connection()
    try:
        sql = "SELECT memory_id, fact, category, created_at, updated_at FROM memories WHERE resident_id = ? AND consent_given = 1"
        params: list[Any] = [resident_id]
        if query and query.strip():
            sql += " AND (fact LIKE ? OR category LIKE ?)"
            params.extend([f"%{query.strip()}%", f"%{query.strip()}%"])
        sql += " ORDER BY updated_at DESC"
        return [dict(row) for row in connection.execute(sql, params).fetchall()]
    finally:
        connection.close()


def update_memory(resident_id: str, memory_id: int, fact: str, category: str | None = None) -> bool:
    """Update a resident's own memory; another resident's row cannot be changed."""
    resident_id = _required(resident_id, "resident_id", 100)
    fact = _required(fact, "fact", 500)
    connection = get_connection()
    try:
        if category is None:
            cursor = connection.execute(
                "UPDATE memories SET fact = ?, updated_at = CURRENT_TIMESTAMP WHERE memory_id = ? AND resident_id = ? AND consent_given = 1",
                (fact, memory_id, resident_id),
            )
        else:
            category = _required(category, "category", 50)
            cursor = connection.execute(
                "UPDATE memories SET fact = ?, category = ?, updated_at = CURRENT_TIMESTAMP WHERE memory_id = ? AND resident_id = ? AND consent_given = 1",
                (fact, category, memory_id, resident_id),
            )
        changed = cursor.rowcount == 1
        if changed:
            # Remove cached copies of superseded facts and pending actions atomically.
            connection.execute("DELETE FROM conversation_state WHERE resident_id = ?", (resident_id,))
        connection.commit()
        return changed
    finally:
        connection.close()


def delete_memory(resident_id: str, memory_id: int) -> bool:
    """Permanently delete a memory from SQLite, scoped to its resident."""
    resident_id = _required(resident_id, "resident_id", 100)
    connection = get_connection()
    try:
        cursor = connection.execute(
            "DELETE FROM memories WHERE memory_id = ? AND resident_id = ?",
            (memory_id, resident_id),
        )
        changed = cursor.rowcount == 1
        if changed:
            connection.execute("DELETE FROM conversation_state WHERE resident_id = ?", (resident_id,))
        connection.commit()
        return changed
    finally:
        connection.close()


def _required(value: Any, field: str, maximum: int) -> str:
    if not isinstance(value, str) or not value.strip() or len(value.strip()) > maximum:
        raise ValueError(f"{field} must be non-empty text of at most {maximum} characters")
    return value.strip()
