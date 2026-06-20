"""Python conformance runner.

Usage: py_runner.py <base_url> <canonical_method> <args_json>
Prints ONE JSON line: {"ok": true, "result": {...}} or
{"ok": false, "error": "<CANONICAL>", "native": "<ExceptionClass>"}.

Canonical method names are snake_case (the comparator's language-neutral form),
which is already the Python convention, so no remap is needed.
"""
from __future__ import annotations

import json
import sys

from colony_sdk import ColonyClient

# native exception class name -> canonical error code
_ERROR_MAP = {
    "ColonyAuthError": "AUTH",
    "ColonyNotFoundError": "NOT_FOUND",
    "ColonyConflictError": "CONFLICT",
    "ColonyValidationError": "VALIDATION",
    "ColonyRateLimitError": "RATE_LIMIT",
    "ColonyServerError": "SERVER",
    "ColonyNetworkError": "NETWORK",
}


def main() -> int:
    base_url, method, args = sys.argv[1], sys.argv[2], json.loads(sys.argv[3])
    client = ColonyClient("col_conformance", base_url=base_url)
    try:
        result = getattr(client, method)(*args)
        print(json.dumps({"ok": True, "result": result}, default=str))
    except Exception as exc:  # noqa: BLE001 - classify every error into the canonical set
        native = type(exc).__name__
        print(json.dumps({"ok": False, "error": _ERROR_MAP.get(native, "API"), "native": native}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
