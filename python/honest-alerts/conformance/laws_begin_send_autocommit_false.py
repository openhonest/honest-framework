# scenario: begin_send refuses autocommit False as unavailable and executes nothing
# inherits: hd=python/honest-alerts/honest-alerts.hd::begin_send -> feature=specs/features/honest-alerts.feature::begin_send refuses autocommit False as unavailable and executes nothing
"""begin_send cannot own a transaction under autocommit=False."""

import sqlite3

from honest_alerts.boundary import begin_send
from tx_harness import *

def probe_begin_send_autocommit_false():
    """unavailable, a detail naming autocommit=False, nothing prepared."""
    bad = []
    if not AUTOCOMMIT_SUPPORTED:
        return bad
    conn = sqlite3.connect(":memory:", autocommit=False)
    seen = watch(conn, ())
    result, raised = attempt(begin_send, conn)
    expect(bad, "autocommit=False", "raise", raised, None)
    result = result or {}
    expect(bad, "autocommit=False", "answer", result.get("answer"), "unavailable")
    if "autocommit=False" not in str(result.get("detail")):
        bad.append(f"autocommit=False: detail -> {result.get('detail')!r}, expected it to name autocommit=False")
    expect(bad, "autocommit=False", "operations", list(seen), [])
    conn.close()
    return bad


if __name__ == "__main__":
    failures = probe_begin_send_autocommit_false()
    for line in failures:
        print(line)
    raise SystemExit(1 if failures else 0)
