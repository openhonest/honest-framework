# scenario: begin_send answers unavailable when the transaction cannot be established or read
# inherits: hd=python/honest-alerts/honest-alerts.hd::begin_send -> feature=specs/features/honest-alerts.feature::begin_send answers unavailable when the transaction cannot be established or read
"""A closed connection, an object without in_transaction and a refused BEGIN are all unavailable."""

import sqlite3

from honest_alerts.boundary import begin_send
from tx_harness import *

def _closed():
    conn = sqlite3.connect(":memory:")
    conn.close()
    return conn


def _begin_refused():
    conn = sqlite3.connect(":memory:")
    watch(conn, ("BEGIN",))
    return conn


# (name, connection builder, text the detail carries)
_CASES = [("closed connection", _closed, "closed database"),
          ("no in_transaction attribute", object, "in_transaction"),
          ("BEGIN refused", _begin_refused, "not authorized")]


def probe_begin_send_unavailable():
    """unavailable with the error string in detail, nothing raised."""
    bad = []
    for name, build, reason in _CASES:
        result, raised = attempt(begin_send, build())
        expect(bad, name, "raise", raised, None)
        result = result or {}
        expect(bad, name, "answer", result.get("answer"), "unavailable")
        if reason not in str(result.get("detail")):
            bad.append(f"{name}: detail -> {result.get('detail')!r}, expected the error naming {reason!r}")
    return bad


if __name__ == "__main__":
    failures = probe_begin_send_unavailable()
    for line in failures:
        print(line)
    raise SystemExit(1 if failures else 0)
