"""Allowlisted dispatcher for resident-facing backend tools."""

import re
from dataclasses import dataclass
from typing import Any, Callable

from tools._common import (
    Result,
    failure,
    handle_validation_error,
    validate_resident_id,
)
from tools.booking_tools import (
    book_clubhouse,
    cancel_clubhouse_booking,
    check_clubhouse_availability,
    get_booking_details,
)
from tools.complaint_tools import get_complaint_status, raise_complaint
from tools.payment_tools import get_payment_history, get_pending_dues
from tools.resident_tools import get_resident_details


@dataclass(frozen=True)
class ToolSpec:
    """Describe one approved tool and the arguments it accepts."""

    handler: Callable[..., Result]
    required_arguments: frozenset[str]
    optional_arguments: frozenset[str] = frozenset()


_TOOL_ALLOWLIST: dict[str, ToolSpec] = {
    "check_clubhouse_availability": ToolSpec(
        check_clubhouse_availability,
        frozenset({"booking_date"}),
        frozenset({"start_time", "end_time", "time_of_day"}),
    ),
    "book_clubhouse": ToolSpec(
        book_clubhouse,
        frozenset({"booking_date", "start_time", "end_time", "confirmed"}),
    ),
    "cancel_clubhouse_booking": ToolSpec(
        cancel_clubhouse_booking,
        frozenset({"booking_id", "confirmed"}),
    ),
    "get_booking_details": ToolSpec(
        get_booking_details, frozenset({"booking_id"})
    ),
    "raise_complaint": ToolSpec(
        raise_complaint,
        frozenset({"category", "description"}),
        frozenset({"priority", "confirmed", "request_id"}),
    ),
    "get_complaint_status": ToolSpec(
        get_complaint_status, frozenset({"complaint_id"})
    ),
    "get_pending_dues": ToolSpec(get_pending_dues, frozenset()),
    "get_payment_history": ToolSpec(get_payment_history, frozenset()),
    "get_resident_details": ToolSpec(get_resident_details, frozenset()),
}

_IDENTITY_ARGUMENT_NAMES = frozenset(
    {
        "accountid",
        "authenticatedresidentid",
        "authenticateduserid",
        "customer",
        "customerid",
        "memberid",
        "ownerid",
        "principalid",
        "profileid",
        "resident",
        "residentid",
        "residentidentifier",
        "tenant",
        "tenantid",
        "user",
        "userid",
    }
)


def _contains_identity_field(value: Any) -> bool:
    """Detect identity fields, including inside nested argument values."""
    if isinstance(value, dict):
        for key, nested_value in value.items():
            if isinstance(key, str):
                normalized_key = re.sub(r"[^a-z0-9]", "", key.casefold())
                if normalized_key in _IDENTITY_ARGUMENT_NAMES:
                    return True
            if _contains_identity_field(nested_value):
                return True
    elif isinstance(value, (list, tuple)):
        return any(_contains_identity_field(item) for item in value)
    return False


def select_tool_arguments(tool_name: str, entities: dict[str, Any]) -> dict[str, Any]:
    """Select the registered tool's fields from a broader NLP extraction."""
    spec = _TOOL_ALLOWLIST[tool_name]
    accepted = spec.required_arguments | spec.optional_arguments
    return {name: value for name, value in entities.items() if name in accepted}


def execute_tool(
    tool_name: str,
    arguments: dict[str, Any],
    resident_id: str,
) -> Result:
    """Run an allowlisted tool using the trusted resident ID separately."""
    if not isinstance(tool_name, str) or tool_name not in _TOOL_ALLOWLIST:
        return failure("Unknown tool name.", "unknown_tool")
    if not isinstance(arguments, dict):
        return failure("arguments must be a dictionary.", "validation_error")
    if not all(isinstance(key, str) for key in arguments):
        return failure("Argument names must be text.", "validation_error")
    if _contains_identity_field(arguments):
        return failure(
            "Resident identity must be supplied separately from arguments.",
            "identity_argument_not_allowed",
        )

    try:
        trusted_resident_id = validate_resident_id(resident_id)
    except ValueError as error:
        return handle_validation_error(error)

    spec = _TOOL_ALLOWLIST[tool_name]
    accepted_arguments = spec.required_arguments | spec.optional_arguments
    unexpected_arguments = set(arguments) - accepted_arguments
    if unexpected_arguments:
        names = ", ".join(sorted(unexpected_arguments))
        return failure(f"Unexpected arguments: {names}.", "unexpected_arguments")

    missing_arguments = spec.required_arguments - set(arguments)
    if missing_arguments:
        names = ", ".join(sorted(missing_arguments))
        return failure(f"Missing required arguments: {names}.", "missing_arguments")

    return spec.handler(resident_id=trusted_resident_id, **dict(arguments))
