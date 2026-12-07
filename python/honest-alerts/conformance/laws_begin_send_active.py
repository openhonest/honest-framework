# scenario: begin_send answers active and leaves a pre-open transaction untouched
# inherits: hd=python/honest-alerts/honest-alerts.hd::begin_send -> feature=specs/features/honest-alerts.feature::begin_send answers active and leaves a pre-open transaction untouched
"""begin_send answers active inside a caller transaction."""

from honest_alerts import NOTHING
from honest_alerts.boundary import begin_send
from tx_harness import *

def probe_begin_send_active():
    """active, detail NOTHING, nothing prepared, the caller row still uncommitted."""
    bad = []
    for name, kwargs in ALL_MODES:
        uri, keeper = database("none")
        conn = connect(uri, kwargs)
        hold_caller_row(conn, kwargs)
        seen = watch(conn, ())
        result, raised = attempt(begin_send, conn)
        expect(bad, name, "raise", raised, None)
        expect(bad, name, "result", result, {"answer": "active", "detail": NOTHING})
        expect(bad, name, "operations", list(seen), [])
        expect(bad, name, "conn.in_transaction", conn.in_transaction, True)
        conn.set_authorizer(None)
        expect(bad, name, "caller row on conn", caller_rows(conn), 1)
        if conn.in_transaction:
            conn.execute("ROLLBACK")
        expect(bad, name, "caller row after the caller rolls back", caller_rows(conn), 0)
        conn.close()
        keeper.close()
    return bad


if __name__ == "__main__":
    failures = probe_begin_send_active()
    for line in failures:
        print(line)
    raise SystemExit(1 if failures else 0)
