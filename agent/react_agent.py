"""Transparent ReAct-style orchestration for ServiceMate residents."""

import sqlite3
import uuid
from time import perf_counter
from typing import Any

from llm import NLPError, parse_intent
from memory.short_term import append_turn, get_state, save_state
from memory.long_term import create_memory, update_memory, delete_memory, retrieve_memory
from .executor import execute_registered_tool
from telemetry import record_call
from tools.registry import select_tool_arguments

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
MEMORY_ACTIONS = {"save_memory", "update_memory", "delete_memory"}


def process_message(message: str, resident_id: str) -> dict[str, Any]:
    """Process one message using authenticated resident identity from the caller."""
    try:
        return _process_message(message, resident_id)
    except sqlite3.Error:
        return _response("Conversation storage is unavailable. Check any pending operation's status before retrying.",
                         "error")


def _process_message(message: str, resident_id: str) -> dict[str, Any]:
    if not isinstance(message, str) or not message.strip():
        return _response("Please enter a message.", "invalid_input")
    if not isinstance(resident_id, str) or not resident_id.strip():
        return _response("Authenticated resident identity is required.", "unauthorized")
    resident_id = resident_id.strip()
    message = message.strip()
    append_turn(resident_id, "user", message)
    state = get_state(resident_id)

    pending = state.get("pending_confirmation")
    answer = message.casefold().strip().rstrip(".! ")
    if pending and answer in CONFIRM_WORDS:
        return _execute_pending(resident_id, pending)
    if pending and answer in REJECT_WORDS:
        state.pop("pending_confirmation", None)
        state.pop("complaint_request_id", None)
        save_state(resident_id, state)
        append_turn(resident_id, "assistant", "Okay, I have not carried out that action.")
        return _response("Okay, I have not carried out that action.", "cancelled")

    try:
        memories = retrieve_memory(resident_id)
        parsed = parse_intent(message, {
            "resident_id": resident_id,
            "pending_request": state.get("pending_request", {}),
            "turns": state.get("turns", [])[-8:],
            "memories": memories[:10],
        })
    except NLPError:
        return _response("I couldn't understand the request right now. Please try again.", "nlp_error")
    except (ValueError, TypeError):
        return _response("The request could not be parsed. Please rephrase it.", "invalid_request")

    # The parser's resident_id is never used for authorization or tool execution.
    intent = parsed.intent
    # A new utterance supersedes any earlier unconfirmed action.
    state.pop("pending_confirmation", None)
    state.pop("complaint_request_id", None)
    if intent == "ambiguous":
        save_state(resident_id, state)
        return _reply(resident_id, parsed.clarification_question or "What would you like help with?", "needs_clarification")
    if intent == "recall_memory":
        save_state(resident_id, state)
        return _reply(resident_id, "Here are your saved preferences." if memories else "You have no saved preferences.",
                      "success", data=memories)
    if intent == "unsupported" or intent not in INTENT_TO_TOOL.keys() | MEMORY_ACTIONS:
        save_state(resident_id, state)
        return _response("I can help with clubhouse bookings, complaints and maintenance payments.", "unsupported")
    entities = parsed.entities.model_dump(mode="json", exclude_none=True)
    if parsed.next_action == "clarify" or parsed.missing_fields:
        question = parsed.clarification_question or "Could you provide the missing details?"
        state["missing_fields"] = parsed.missing_fields
        state["last_intent"] = intent
        state["pending_request"] = {"intent": intent, "entities": entities}
        save_state(resident_id, state)
        append_turn(resident_id, "assistant", question)
        return _response(question, "needs_clarification")

    tool_name = INTENT_TO_TOOL.get(intent, intent)
    state.pop("pending_request", None)
    arguments = entities if intent in MEMORY_ACTIONS else select_tool_arguments(tool_name, entities)
    if intent in {"book_clubhouse", "cancel_clubhouse_booking", "raise_complaint"} | MEMORY_ACTIONS:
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
    return _reply(resident_id, result.get("message", "The operation could not be completed."),
                  "success" if result.get("success") else "error", data=result.get("data"))


def _execute_pending(resident_id: str, pending: dict[str, Any]) -> dict[str, Any]:
    tool_name = pending.get("tool_name")
    arguments = pending.get("arguments")
    if tool_name not in {"book_clubhouse", "cancel_clubhouse_booking", "raise_complaint"} | MEMORY_ACTIONS or not isinstance(arguments, dict):
        state = get_state(resident_id)
        state.pop("pending_confirmation", None)
        save_state(resident_id, state)
        return _response("The pending action is invalid. Please submit the request again.", "invalid_pending_action")
    # Apply the contract again to pending state saved by older app versions.
    confirmed_arguments = (dict(arguments) if tool_name in MEMORY_ACTIONS
                           else select_tool_arguments(tool_name, arguments))
    confirmed_arguments["confirmed"] = True
    if pending.get("uncertain"):
        return _reply(resident_id, "The earlier operation may still be running. Check its status before submitting again.",
                      "error")
    if tool_name in MEMORY_ACTIONS:
        started = perf_counter()
        try:
            result = _change_memory(tool_name, arguments, resident_id)
        except (ValueError, KeyError):
            result = {"success": False, "message": "The preference details are invalid.",
                      "data": None, "error": "validation_error"}
        record_call("tool", tool_name=tool_name,
                    status="success" if result["success"] else result.get("error", "memory_error"),
                    latency_seconds=perf_counter() - started)
    else:
        result = _run_confirmed_plan(tool_name, confirmed_arguments, resident_id)
    state = get_state(resident_id)
    if result.get("error") == "tool_timeout":
        pending["uncertain"] = True
        state["pending_confirmation"] = pending
    elif result.get("error") in {"database_error", "tool_execution_error"}:
        state["pending_confirmation"] = pending
    else:
        state.pop("pending_confirmation", None)
        state.pop("complaint_request_id", None)
    state["last_observation"] = result
    save_state(resident_id, state)
    append_turn(resident_id, "tool", result.get("message", ""), result)
    return _reply(resident_id, result.get("message", "The operation could not be completed."),
                  "success" if result.get("success") else "error", data=result.get("data"),
                  reset_history=result.get("reset_history", False))


def _run_confirmed_plan(tool_name: str, arguments: dict, resident_id: str) -> dict:
    """Observe each allowlisted step and stop at failure, within three tool calls."""
    step = "check_clubhouse_availability" if tool_name == "book_clubhouse" else tool_name
    step_arguments = ({key: arguments[key] for key in ("booking_date", "start_time", "end_time")}
                      if tool_name == "book_clubhouse" else arguments)
    created = None
    for _ in range(3):
        result = execute_registered_tool(step, step_arguments, resident_id)
        append_turn(resident_id, "tool", result.get("message", ""), result)
        if not result.get("success"):
            if created:
                return {**created, "message": "The booking was created. Its details could not be refreshed."}
            return result
        if step == "check_clubhouse_availability":
            if not result.get("data", {}).get("available"):
                return {"success": False, "message": "That slot is unavailable. Please choose another time.",
                        "data": result.get("data"), "error": "slot_unavailable"}
            # Execute the confirmed write only after observing availability.
            step = "book_clubhouse"
            step_arguments = arguments
        elif step == "book_clubhouse":
            created = result
            step = "get_booking_details"
            step_arguments = {"booking_id": result["data"]["booking_id"]}
        else:
            return result
    return created or result


def _change_memory(action: str, arguments: dict, resident_id: str) -> dict:
    """Apply a confirmed, resident-scoped preference change."""
    if action == "save_memory":
        return create_memory(resident_id, arguments["fact"], arguments["category"], consent=True)
    if action == "update_memory":
        changed = update_memory(resident_id, arguments["memory_id"], arguments["fact"])
    else:
        changed = delete_memory(resident_id, arguments["memory_id"])
    messages = {"update_memory": "Preference updated.", "delete_memory": "Preference forgotten."}
    return {"success": changed, "message": messages[action] if changed else "Preference not found.",
            "data": None, "reset_history": changed}


def _reply(resident_id: str, message: str, status: str, **kwargs) -> dict:
    append_turn(resident_id, "assistant", message)
    return _response(message, status, **kwargs)


def _confirmation_prompt(intent: str, arguments: dict[str, Any]) -> str:
    if intent == "save_memory":
        return f"May I remember this preference: {arguments['fact']}? Reply yes or no."
    if intent == "update_memory":
        return f"Replace preference {arguments['memory_id']} with {arguments['fact']}? Reply yes or no."
    if intent == "delete_memory":
        return f"Forget preference {arguments['memory_id']}? Reply yes or no."
    if intent == "book_clubhouse":
        return (f"Please confirm this clubhouse booking: {arguments['booking_date']}, "
                f"{arguments['start_time']}–{arguments['end_time']}. Reply yes to book or no to cancel.")
    if intent == "cancel_clubhouse_booking":
        return f"Please confirm cancellation of booking {arguments['booking_id']}. Reply yes to cancel or no to keep it."
    return (f"Please confirm filing this {arguments.get('category', 'maintenance')} complaint: "
            f"{arguments.get('description', '')}. Reply yes to submit or no to cancel.")


def _response(message: str, status: str, *, pending_confirmation: bool = False,
              data: Any = None, reset_history: bool = False) -> dict[str, Any]:
    return {"message": message, "status": status,
            "pending_confirmation": pending_confirmation, "data": data, "reset_history": reset_history}
