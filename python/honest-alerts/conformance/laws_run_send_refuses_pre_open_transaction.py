# scenario: run_send refuses a pre-open caller transaction and leaves it untouched
# inherits: hd=python/honest-alerts/honest-alerts.hd::run_send -> feature=specs/features/honest-alerts.feature::run_send refuses a pre-open caller transaction and leaves it untouched
"""run_send answers transaction_active and neither writes nor ends the caller's transaction."""

import re

from honest_alerts import run_send
from laws_run_send import _GIVEN
from tx_harness import *

def _send(conn, given):
    return attempt(lambda: run_send(**given, conn=conn))

def _is_id(value):
    return isinstance(value, str) and len(value) == 36 and value[14] == "7"


# A transaction already in progress, and an instruction that ends it or retries.
CAUSE = ("in progress", "already open", "already active", "already has")
ACTIONS = ("commit", "roll back", "rollback", "end", "finish", "close", "retry")

def _message_faults(name, message):
    """The message names the cause and, separately, what the caller should do instead."""
    text = message.lower() if isinstance(message, str) else ""
    bad = []
    if "transaction" not in text or not any(phrase in text for phrase in CAUSE):
        bad.append(f"{name}: message must name the cause, got {message!r}")
    if not any(re.search(rf"\b{verb}\b", text) for verb in ACTIONS):
        bad.append(f"{name}: message must say what the caller should do instead, got {message!r}")
    return bad


def probe_run_send_refuses_pre_open_transaction():
    """transaction_active client Fault; no insert, no BEGIN/COMMIT/ROLLBACK; the caller row stays uncommitted."""
    bad = []
    for name, kwargs in ALL_MODES:
        uri, keeper = database("none")
        conn = connect(uri, kwargs)
        hold_caller_row(conn, kwargs)
        seen = watch(conn, ())
        result, raised = _send(conn, _GIVEN)
        expect(bad, name, "raise", raised, None)
        result = result or {}
        expect(bad, name, "(code, category)", (result.get("code"), result.get("category")), ("transaction_active", "client"))
        bad.extend(_message_faults(name, result.get("message")))
        detail = result.get("detail") or {}
        if sorted(detail) != ["message_id"] or not _is_id(detail.get("message_id")):
            bad.append(f"{name}: detail -> {detail!r}, expected only the generated message_id")
        expect(bad, name, "inserts and transaction operations", list(seen), [])
        expect(bad, name, "conn.in_transaction", conn.in_transaction, True)
        conn.set_authorizer(None)
        expect(bad, name, "caller row on conn", caller_rows(conn), 1)
        if conn.in_transaction:
            conn.execute("ROLLBACK")
        expect(bad, name, "caller row after the caller rolls back", caller_rows(conn), 0)
        conn.close()
        expect(bad, name, "committed (deliveries, events)", committed(keeper), (0, 0))
        keeper.close()
    return bad


if __name__ == "__main__":
    failures = probe_run_send_refuses_pre_open_transaction()
    for line in failures:
        print(line)
    raise SystemExit(1 if failures else 0)
