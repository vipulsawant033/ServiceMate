"""Safe execution wrapper around the existing backend tool registry."""

from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutureTimeout
from typing import Any
from time import perf_counter

from tools import execute_tool
from telemetry import record_call

TOOL_TIMEOUT_SECONDS = 15


def execute_registered_tool(
    tool_name: str, arguments: dict[str, Any], resident_id: str
) -> dict[str, Any]:
    """Execute one registered tool with trusted identity and bounded wait time."""
    pool = ThreadPoolExecutor(max_workers=1)
    started = perf_counter()
    future = pool.submit(execute_tool, tool_name, arguments, resident_id)
    try:
        result = future.result(timeout=TOOL_TIMEOUT_SECONDS)
        if not isinstance(result, dict) or not isinstance(result.get("success"), bool):
            record_call("tool", tool_name=tool_name, status="invalid_result", latency_seconds=perf_counter() - started)
            return {"success": False, "message": "The backend returned an invalid result.",
                    "data": None, "error": "invalid_tool_result"}
        record_call("tool", tool_name=tool_name, status="success" if result["success"] else result.get("error"),
                    latency_seconds=perf_counter() - started)
        return result
    except FutureTimeout:
        record_call("tool", tool_name=tool_name, status="timeout", latency_seconds=perf_counter() - started)
        future.cancel()
        return {"success": False, "message": "The operation timed out. Please check its status before retrying.",
                "data": None, "error": "tool_timeout"}
    except Exception:
        record_call("tool", tool_name=tool_name, status="error", latency_seconds=perf_counter() - started)
        return {"success": False, "message": "The operation could not be completed.",
                "data": None, "error": "tool_execution_error"}
    finally:
        # Do not wait for a timed-out backend call when returning to the caller.
        pool.shutdown(wait=False, cancel_futures=True)
