# scenario: commit_send reports a failed commit by value without rolling back
# inherits: hd=python/honest-alerts/honest-alerts.hd::commit_send -> feature=specs/features/honest-alerts.feature::commit_send reports a failed commit by value without rolling back
"""A COMMIT sqlite refuses comes back as CommitFailed; the transaction is left for run_send to end."""

from honest_alerts import commit_send
from tx_harness import *

def probe_commit_send_failed_without_rollback():
    """CommitFailed with the driver string, no ROLLBACK prepared, the transaction still open."""
    bad = []
    for name, kwargs in ALL_MODES:
        uri, keeper = database("commit")
        conn = connect(uri, kwargs)
        conn.execute("BEGIN")
        conn.execute("INSERT INTO fk_child VALUES (404)")
        seen = watch(conn, ())
        result, raised = attempt(commit_send, conn)
        expect(bad, name, "raise", raised, None)
        expect(bad, name, "result", result, {"detail": "FOREIGN KEY constraint failed"})
        expect(bad, name, "transaction operations", list(seen), ["COMMIT"])
        expect(bad, name, "conn.in_transaction", conn.in_transaction, True)
        conn.close()
        keeper.close()
    return bad


if __name__ == "__main__":
    failures = probe_commit_send_failed_without_rollback()
    for line in failures:
        print(line)
    raise SystemExit(1 if failures else 0)
