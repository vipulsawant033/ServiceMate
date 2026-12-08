"""Transparent ReAct-style orchestration for ServiceMate residents."""

import uuid
from typing import Any

from llm import NLPError, parse_intent
from memory.short_term import append_turn, get_state, save_state
from .executor import execute_registered_tool

INTENT_TO_TOOL = {
    "check_clubhouse_availability": "check_clubhouse_availability",
    "book_clubhouse": "book_clubhouse",
    "cancel_clubhouse_booking": "cancel_clubhouse_booking",
    "get_booking_details": "get_booking_details",
    "raise_complaint": "raise_complaint",
    "get_complaint_status": "get_complaint_status",
    "get_pending_dues": "get_pending_dues",
    "get_payment_history": "get_payment_history",
}
CONFIRM_WORDS = {"yes", "yes please", "confirm", "confirmed", "हाँ", "हां", "जी हाँ", "haan", "han", "ha", "kar do", "बुक कर दो"}
REJECT_WORDS = {"no", "no thanks", "cancel", "don't", "do not", "नहीं", "नही", "मत करो", "nahi", "nahin", "mat karo"}


def process_message(message: str, resident_id: str) -> dict[str, Any]:
    """Process one message using authenticated resident identity from the caller."""
    if not isinstance(message, str) or not message.strip():
        return _response("Please enter a message.", "invalid_input")
    if not isinstance(resident_id, str) or not resident_id.strip():
        return _response("Authenticated resident identity is required.", "unauthorized")
    resident_id = resident_id.strip()
    message = message.strip()
    state = get_state(resident_id)
    append_turn(resident_id, "user", message)

    pending = state.get("pending_confirmation")
    answer = message.casefold().strip().rstrip(".! ")
    if pending and answer in CONFIRM_WORDS:
        return _execute_pending(resident_id, pending)
    if pending and answer in REJECT_WORDS:
        state.pop("pending_confirmation", None)
        save_state(resident_id, state)
        append_turn(resident_id, "assistant", "Okay, I have not carried out that action.")
        return _response("Okay, I have not carried out that action.", "cancelled")

    try:
        parsed = parse_intent(message, {"resident_id": resident_id})
    except NLPError:
        return _response("I couldn't understand the request right now. Please try again.", "nlp_error")
    except (ValueError, TypeError):
        return _response("The request could not be parsed. Please rephrase it.", "invalid_request")

    # The parser's resident_id is never used for authorization or tool execution.
    intent = parsed.intent
    if intent == "unsupported" or intent not in INTENT_TO_TOOL:
        return _response("I can help with clubhouse bookings, complaints and maintenance payments.", "unsupported")
    if parsed.next_action == "clarify" or parsed.missing_fields:
        question = parsed.clarification_question or "Could you provide the missing details?"
        state["missing_fields"] = parsed.missing_fields
        state["last_intent"] = intent
        save_state(resident_id, state)
        append_turn(resident_id, "assistant", question)
        return _response(question, "needs_clarification")

    tool_name = INTENT_TO_TOOL[intent]
    entities = parsed.entities.model_dump(exclude_none=True)
    arguments = {key: value for key, value in entities.items() if key != "resident_id"}
    if intent in {"book_clubhouse", "cancel_clubhouse_booking", "raise_complaint"}:
        if intent == "raise_complaint":
            arguments["request_id"] = state.get("complaint_request_id") or str(uuid.uuid4())
            state["complaint_request_id"] = arguments["request_id"]
        pending = {"tool_name": tool_name, "arguments": arguments}
        state["pending_confirmation"] = pending
        state.pop("missing_fields", None)
        save_state(resident_id, state)
        prompt = _confirmation_prompt(intent, arguments)
        append_turn(resident_id, "assistant", prompt)
        return _response(prompt, "pending_confirmation", pending_confirmation=True, data=arguments)

    result = execute_registered_tool(tool_name, arguments, resident_id)
    state["last_observation"] = result
    state.pop("missing_fields", None)
    save_state(resident_id, state)
    append_turn(resident_id, "tool", result.get("message", ""), result)
    return _response(result.get("message", "The operation could not be completed."),
                     "success" if result.get("success") else "error", data=result.get("data"))


def _execute_pending(resident_id: str, pending: dict[str, Any]) -> dict[str, Any]:
    tool_name = pending.get("tool_name")
    arguments = pending.get("arguments")
    if tool_name not in {"book_clubhouse", "cancel_clubhouse_booking", "raise_complaint"} or not isinstance(arguments, dict):
        state = get_state(resident_id)
        state.pop("pending_confirmation", None)
        save_state(resident_id, state)
        return _response("The pending action is invalid. Please submit the request again.", "invalid_pending_action")
    confirmed_arguments = dict(arguments)
    confirmed_arguments["confirmed"] = True
    result = execute_registered_tool(tool_name, confirmed_arguments, resident_id)
    state = get_state(resident_id)
    state.pop("pending_confirmation", None)
    state.pop("complaint_request_id", None)
    state["last_observation"] = result
    save_state(resident_id, state)
    append_turn(resident_id, "tool", result.get("message", ""), result)
    return _response(result.get("message", "The operation could not be completed."),
                     "success" if result.get("success") else "error", data=result.get("data"))


def _confirmation_prompt(intent: str, arguments: dict[str, Any]) -> str:
    if intent == "book_clubhouse":
        return (f"Please confirm this clubhouse booking: {arguments['booking_date']}, "
                f"{arguments['start_time']}–{arguments['end_time']}. Reply yes to book or no to cancel.")
    if intent == "cancel_clubhouse_booking":
        return f"Please confirm cancellation of booking {arguments['booking_id']}. Reply yes to cancel or no to keep it."
    return (f"Please confirm filing this {arguments.get('category', 'maintenance')} complaint: "
            f"{arguments.get('description', '')}. Reply yes to submit or no to cancel.")


def _response(message: str, status: str, *, pending_confirmation: bool = False, data: Any = None) -> dict[str, Any]:
    return {"message": message, "status": status,
            "pending_confirmation": pending_confirmation, "data": data}
