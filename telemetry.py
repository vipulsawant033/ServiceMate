"""Optional append-only call metadata without resident messages or tool arguments."""

import json
import os
import threading
import warnings
from datetime import datetime, timezone
from pathlib import Path

_LOCK = threading.Lock()


def record_call(kind: str, **metadata) -> None:
    """Append one metadata record when SERVICEMATE_LOG_PATH is configured."""
    destination = os.environ.get("SERVICEMATE_LOG_PATH")
    if not destination:
        return
    record = {"timestamp": datetime.now(timezone.utc).isoformat(), "kind": kind,
              "case_id": os.environ.get("SERVICEMATE_CASE_ID"), **metadata}
    path = Path(destination)
    try:
        with _LOCK:
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("a", encoding="utf-8") as stream:
                stream.write(json.dumps(record, ensure_ascii=False) + "\n")
    except OSError:
        # A log write must never turn a committed operation into an apparent failure.
        warnings.warn("Call metadata could not be written.", RuntimeWarning, stacklevel=2)
