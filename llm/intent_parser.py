"""Convert model extractions into validated, deterministic routing decisions."""

import json
from datetime import datetime, timedelta, timezone

from pydantic import ValidationError

from . import client
from .prompts import system_prompt
from .schemas import Extraction, ParsedIntent

SLOT = ("booking_date", "start_time", "end_time")
REQUIRED = {
    "check_clubhouse_availability": ("booking_date",),
    "book_clubhouse": ("resident_id", *SLOT),
    "cancel_clubhouse_booking": ("resident_id", "booking_id"),
    "get_booking_details": ("resident_id", "booking_id"),
    "raise_complaint": ("resident_id", "category", "description"),
    "get_complaint_status": ("resident_id", "complaint_id"),
    "get_pending_dues": ("resident_id",),
    "get_payment_history": ("resident_id",),
    "save_memory": ("fact", "category"),
    "update_memory": ("memory_id", "fact"),
    "delete_memory": ("memory_id",),
    "recall_memory": (),
}
QUESTIONS = {
    "english": ("What would you like help with?", "Could you provide {fields}?"),
    "hindi": ("आपको किस काम में मदद चाहिए?", "कृपया ये जानकारी दें: {fields}।"),
    "hinglish": ("Aapko kis kaam mein help chahiye?", "Kya aap {fields} bata sakte hain?"),
}
HINDI_FIELDS = dict(zip(
    ("resident_id", *SLOT, "booking_id", "complaint_id", "category", "description", "fact", "memory_id"),
    ("निवासी आईडी", "बुकिंग की तारीख", "शुरू होने का समय", "समाप्ति का समय",
     "बुकिंग आईडी", "शिकायत आईडी", "शिकायत का प्रकार", "शिकायत का विवरण", "पसंद", "मेमोरी आईडी"), strict=True,
))


def parse_intent(message: str, context: dict | None = None) -> ParsedIntent:
    """Parse a resident message; context may include resident_id and reference_date."""
    if not isinstance(message, str) or not message.strip():
        raise ValueError("message must be non-empty text")
    if context is not None and not isinstance(context, dict):
        raise ValueError("context must be a JSON object")
    context = context or {}
    today = datetime.now(timezone(timedelta(hours=5, minutes=30))).date().isoformat()
    payload = {"message": message, "reference_date": context.get("reference_date", today),
               "context": context}
    raw, tokens = client.complete([
        {"role": "system", "content": system_prompt()},
        {"role": "user", "content": json.dumps(payload, ensure_ascii=False, allow_nan=False)},
    ])
    try:
        extracted = Extraction.model_validate_json(raw)
    except ValidationError:
        raise client.InvalidResponse("Model output failed intent validation.") from None

    previous = context.get("pending_request", {})
    if previous.get("intent") == extracted.intent:
        merged = {**previous.get("entities", {}),
                  **extracted.entities.model_dump(mode="json", exclude_none=True)}
        try:
            extracted.entities = type(extracted.entities).model_validate_json(json.dumps(merged))
        except ValidationError:
            raise client.InvalidResponse("Follow-up entities failed validation.") from None
    resident = context.get("resident_id") or extracted.resident_id
    values = {**extracted.entities.model_dump(), "resident_id": resident}
    missing = [field for field in REQUIRED.get(extracted.intent, ()) if not values[field]]
    confirm = extracted.intent in {
        "book_clubhouse", "cancel_clubhouse_booking", "raise_complaint",
        "save_memory", "update_memory", "delete_memory",
    }
    question = extracted.clarification_question
    if extracted.intent == "unsupported":
        action, question = "unsupported", None
    elif extracted.intent == "ambiguous" or missing or question:
        action = "clarify"
        if not question:
            general, specific = QUESTIONS[extracted.language]
            labels = HINDI_FIELDS if extracted.language == "hindi" else {}
            fields = ", ".join(labels.get(f, f.replace("_", " ")) for f in missing)
            question = specific.format(fields=fields) if missing else general
    else:
        action = "confirm" if confirm else "route"
    return ParsedIntent(
        **extracted.model_dump(exclude={"clarification_question", "resident_id"}),
        resident_id=resident, missing_fields=missing, clarification_question=question,
        next_action=action, requires_confirmation=confirm, total_tokens=tokens,
    )
