# scenario: rollback_send
# inherits: hd=python/honest-alerts/honest-alerts.hd::rollback_send -> feature=specs/features/honest-alerts.feature::rollback_send
"""rollback_send discards the owned writes and reports RollbackOutcome or RollbackFailed by value (section 6.1)."""

import sqlite3

from honest_alerts import rollback_send
from tx_harness import *

# (name, refused operations, expected result, transaction still open afterwards)
_CASES = [
    ("rollback succeeds", (), {"rolled_back": True}, False),
    ("rollback refused", ("ROLLBACK",), {"detail": "not authorized"}, True),
]


def probe_rollback_send():
    """The uncommitted row is discarded and the transaction closed, or the driver error comes back by value."""
    bad = []
    for name, refused, wanted, still_open in _CASES:
        conn = sqlite3.connect(":memory:")
        conn.execute("CREATE TABLE t (id TEXT)")
        conn.commit()
        conn.execute("INSERT INTO t VALUES ('uncommitted')")
        seen = watch(conn, refused)
        result, raised = attempt(rollback_send, conn)
        expect(bad, name, "raise", raised, None)
        expect(bad, name, "result", result, wanted)
        expect(bad, name, "transaction operations", list(seen), ["ROLLBACK"])
        expect(bad, name, "conn.in_transaction", conn.in_transaction, still_open)
        if not still_open:
            expect(bad, name, "rows", conn.execute("SELECT count(*) FROM t").fetchone()[0], 0)
        conn.close()
    return bad


if __name__ == "__main__":
    failures = probe_rollback_send()
    for line in failures:
        print(line)
    raise SystemExit(1 if failures else 0)
