"""Small adapter keeping memory retrieval separate from authorization."""

from .long_term import retrieve_memory


def get_relevant_memories(resident_id: str, query: str | None = None) -> list[dict]:
    """Retrieve preferences for the authenticated resident only."""
    return retrieve_memory(resident_id, query)
