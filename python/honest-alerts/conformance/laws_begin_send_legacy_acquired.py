# scenario: begin_send acquires a transaction on a real SQLite connection under legacy transaction control
# inherits: hd=python/honest-alerts/honest-alerts.hd::begin_send -> feature=specs/features/honest-alerts.feature::begin_send acquires a transaction on a real SQLite connection under legacy transaction control
"""begin_send acquires under both legacy isolation levels."""

import sqlite3

from honest_alerts import NOTHING
from honest_alerts.boundary import begin_send
from tx_harness import *

def probe_begin_send_legacy_acquired():
    """acquired, detail NOTHING, a transaction open afterwards."""
    bad = []
    for name, kwargs in LEGACY_MODES:
        conn = sqlite3.connect(":memory:", **kwargs)
        result, raised = attempt(begin_send, conn)
        expect(bad, name, "raise", raised, None)
        expect(bad, name, "result", result, {"answer": "acquired", "detail": NOTHING})
        expect(bad, name, "conn.in_transaction", conn.in_transaction, True)
        conn.close()
    return bad


if __name__ == "__main__":
    failures = probe_begin_send_legacy_acquired()
    for line in failures:
        print(line)
    raise SystemExit(1 if failures else 0)
