# scenario: rollback_send succeeds under autocommit True when SQLite already ended the transaction
# inherits: hd=python/honest-alerts/honest-alerts.hd::rollback_send -> feature=specs/features/honest-alerts.feature::rollback_send succeeds under autocommit True when SQLite already ended the transaction
"""Under autocommit=True with nothing open, rollback_send prepares no ROLLBACK."""

from honest_alerts import rollback_send
from tx_harness import *

def probe_rollback_send_transaction_already_ended():
    """rolled_back true and no statement executed."""
    bad = []
    for name, kwargs in AUTOCOMMIT_MODES:
        uri, keeper = database("none")
        conn = connect(uri, kwargs)
        seen = watch(conn, ())
        result, raised = attempt(rollback_send, conn)
        expect(bad, name, "raise", raised, None)
        expect(bad, name, "result", result, {"rolled_back": True})
        expect(bad, name, "transaction operations", list(seen), [])
        conn.close()
        keeper.close()
    return bad


if __name__ == "__main__":
    failures = probe_rollback_send_transaction_already_ended()
    for line in failures:
        print(line)
    raise SystemExit(1 if failures else 0)
