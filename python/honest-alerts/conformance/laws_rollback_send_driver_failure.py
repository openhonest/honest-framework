# scenario: rollback_send reports a driver rollback failure by value
# inherits: hd=python/honest-alerts/honest-alerts.hd::rollback_send -> feature=specs/features/honest-alerts.feature::rollback_send reports a driver rollback failure by value
"""A ROLLBACK sqlite refuses comes back as RollbackFailed."""

from honest_alerts import rollback_send
from tx_harness import *

def probe_rollback_send_driver_failure():
    """RollbackFailed with the driver string, nothing raised, nothing committed."""
    bad = []
    for name, kwargs in ALL_MODES:
        uri, keeper = database("none")
        conn = connect(uri, kwargs)
        conn.execute("BEGIN")
        conn.execute("INSERT INTO caller_rows VALUES ('owned')")
        seen = watch(conn, ("ROLLBACK",))
        result, raised = attempt(rollback_send, conn)
        expect(bad, name, "raise", raised, None)
        expect(bad, name, "result", result, {"detail": "not authorized"})
        expect(bad, name, "transaction operations", list(seen), ["ROLLBACK"])
        conn.close()
        expect(bad, name, "rows committed", caller_rows(keeper), 0)
        keeper.close()
    return bad


if __name__ == "__main__":
    failures = probe_rollback_send_driver_failure()
    for line in failures:
        print(line)
    raise SystemExit(1 if failures else 0)
