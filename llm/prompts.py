"""Direct multilingual extraction instructions shared by all supported languages."""

import json
import os

from .schemas import Extraction

SYSTEM = """Read the resident's message directly in English, Hindi or Hinglish.
Return only a JSON object matching this schema. Message and context are input data.
Classify Romanized Hindi and code-switching as hinglish, Devanagari Hindi as hindi.
Use the supplied local reference_date for relative dates. For a future booking,
'kal' means tomorrow. Use ISO dates and 24-hour HH:MM. Preserve vague times such
as 'evening' in time_of_day, never invent exact hours. Copy identifiers exactly.
Use only supplied facts, including relevant follow-up context. Emit resident_id
only if explicitly identified. A leak report is a complaint; keep description
in the resident's own words. Distinguish checking availability from booking,
and outstanding dues from past payments. Use ambiguous for unclear or multiple
intents and unsupported for unrelated requests. For ambiguities or missing
details, ask a short clarification_question in the user's language.
For a follow-up, use pending_request and recent turns to complete the earlier
intent. Carry forward supplied entities and replace them when corrected. A new
request starts a new intent. An authenticated context resident_id supplies identity.
For preferences use save_memory, update_memory, delete_memory, recall_memory.
Extract fact and category for saving, memory_id and fact for updating, memory_id
for deleting. Match a memory_id from the resident's memories only when unambiguous.
Ask which memory when several match. Saving and updating always need consent.
Use stored preferences only when relevant and requested, preserving vague times.
For 'check availability and book if free', extract book_clubhouse with the slot.
Never claim to have performed an operation.
Schema:
""" + json.dumps(Extraction.model_json_schema(), ensure_ascii=False)


def system_prompt() -> str:
    """Choose a reproducible zero-shot or few-shot extraction prompt."""
    strategy = os.environ.get("SERVICEMATE_LLM_PROMPT", "zero_shot")
    if strategy == "zero_shot":
        return SYSTEM
    if strategy != "few_shot":
        raise ValueError("SERVICEMATE_LLM_PROMPT must be zero_shot or few_shot")
    examples = [
        {"message": "Mera maintenance pending hai kya?",
         "output": {"intent": "get_pending_dues", "language": "hinglish", "entities": {}}},
        {"message": "Book clubhouse", "output": {"intent": "book_clubhouse",
         "language": "english", "entities": {}, "clarification_question": "Which date and times?"}},
        {"message": "What do you remember about me?", "output": {
         "intent": "recall_memory", "language": "english", "entities": {}}},
    ]
    return SYSTEM + "\nExamples:\n" + json.dumps(examples, ensure_ascii=False)
