"""Memory persistence, consent and resident-isolation tests."""

import pytest

from memory import long_term


@pytest.fixture
def memory_db(tmp_path, monkeypatch):
    from database import db
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "test.db")
    db.initialize_database()
    connection = db.get_connection()
    connection.execute("INSERT INTO residents (resident_id, name, flat_number, phone) VALUES ('R1','A','A-1','111')")
    connection.execute("INSERT INTO residents (resident_id, name, flat_number, phone) VALUES ('R2','B','B-1','222')")
    connection.commit()
    connection.close()


def test_consent_required(memory_db):
    result = long_term.create_memory("R1", "Prefers morning slots", "preference", False)
    assert result["success"] is False
    assert long_term.retrieve_memory("R1") == []


def test_retrieve_update_delete_and_isolation(memory_db):
    created = long_term.create_memory("R1", "Prefers morning slots", "preference", True)
    memory_id = created["data"]["memory_id"]
    assert len(long_term.retrieve_memory("R1", "morning")) == 1
    assert long_term.retrieve_memory("R2") == []
    assert long_term.update_memory("R2", memory_id, "Changed") is False
    assert long_term.update_memory("R1", memory_id, "Prefers evening slots") is True
    assert "evening" in long_term.retrieve_memory("R1")[0]["fact"]
    assert long_term.delete_memory("R2", memory_id) is False
    assert long_term.delete_memory("R1", memory_id) is True
    assert long_term.retrieve_memory("R1") == []
