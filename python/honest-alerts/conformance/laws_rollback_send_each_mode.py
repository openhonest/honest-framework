# scenario: rollback_send discards the owned writes in each supported commit mode
# inherits: hd=python/honest-alerts/honest-alerts.hd::rollback_send -> feature=specs/features/honest-alerts.feature::rollback_send discards the owned writes in each supported commit mode
"""rollback_send discards under legacy control and under autocommit=True."""

from honest_alerts import rollback_send
from tx_harness import *

def probe_rollback_send_each_mode():
    """rollback_send discards under legacy control and under autocommit=True."""
    bad = []
    for name, kwargs in ALL_MODES:
        uri, keeper = database("none")
        conn = connect(uri, kwargs)
        conn.execute("BEGIN")
        conn.execute("INSERT INTO caller_rows VALUES ('owned')")
        result, raised = attempt(rollback_send, conn)
        expect(bad, name, "raise", raised, None)
        expect(bad, name, "result", result, {"rolled_back": True})
        expect(bad, name, "conn.in_transaction", conn.in_transaction, False)
        expect(bad, name, "row on conn", caller_rows(conn), 0)
        if not conn.in_transaction:
            expect(bad, name, "row read by a second connection", caller_rows(keeper), 0)
        conn.close()
        keeper.close()
    return bad


if __name__ == "__main__":
    failures = probe_rollback_send_each_mode()
    for line in failures:
        print(line)
    raise SystemExit(1 if failures else 0)
