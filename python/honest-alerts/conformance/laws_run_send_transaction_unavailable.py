# scenario: run_send returns transaction_unavailable before any write
# inherits: hd=python/honest-alerts/honest-alerts.hd::run_send -> feature=specs/features/honest-alerts.feature::run_send returns transaction_unavailable before any write
"""run_send answers transaction_unavailable for autocommit=False and for a refused BEGIN."""

import sqlite3

import re

from honest_alerts import run_send
from laws_run_send import _GIVEN
from tx_harness import *

def _send(conn, given):
    return attempt(lambda: run_send(**given, conn=conn))

def _is_id(value):
    return isinstance(value, str) and len(value) == 36 and value[14] == "7"

# (name, connect kwargs, refused operations, text detail.detail carries, transaction operations attempted)
_CASES = [("BEGIN refused, " + name, kwargs, ("BEGIN",), "not authorized", ["BEGIN"]) for name, kwargs in ALL_MODES]
if AUTOCOMMIT_SUPPORTED:
    _CASES.append(("autocommit=False", {"autocommit": False}, (), "autocommit=False", []))


# An owned transaction that cannot be established or read, and an instruction about the connection.
CAUSE = ("could not be established", "cannot be established", "could not be read", "cannot be read", "unavailable")
ACTIONS = ("pass", "use", "open a", "supply", "provide", "check", "retry", "reconnect")

def _message_faults(name, message):
    """The message names the cause and, separately, what the caller should do instead."""
    text = message.lower() if isinstance(message, str) else ""
    bad = []
    if "transaction" not in text or not any(phrase in text for phrase in CAUSE):
        bad.append(f"{name}: message must name the cause, got {message!r}")
    if not any(re.search(rf"\b{verb}\b", text) for verb in ACTIONS):
        bad.append(f"{name}: message must say what the caller should do instead, got {message!r}")
    return bad


def probe_run_send_transaction_unavailable():
    """A server Fault carrying the message id and the BeginOutcome detail; nothing written, committed or rolled back."""
    bad = []
    for name, kwargs, refused, reason, operations in _CASES:
        uri, keeper = database("none")
        conn = sqlite3.connect(uri, uri=True, **kwargs)
        seen = watch(conn, refused)
        result, raised = _send(conn, _GIVEN)
        expect(bad, name, "raise", raised, None)
        result = result or {}
        expect(bad, name, "(code, category)", (result.get("code"), result.get("category")), ("transaction_unavailable", "server"))
        bad.extend(_message_faults(name, result.get("message")))
        detail = result.get("detail") or {}
        if sorted(detail) != ["detail", "message_id"] or not _is_id(detail.get("message_id")) or reason not in str(detail.get("detail")):
            bad.append(f"{name}: detail -> {detail!r}, expected message_id and a detail naming {reason!r}")
        expect(bad, name, "inserts and transaction operations", list(seen), operations)
        conn.close()
        expect(bad, name, "committed (deliveries, events)", committed(keeper), (0, 0))
        keeper.close()
    return bad


if __name__ == "__main__":
    failures = probe_run_send_transaction_unavailable()
    for line in failures:
        print(line)
    raise SystemExit(1 if failures else 0)
