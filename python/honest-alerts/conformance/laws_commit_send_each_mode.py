# scenario: commit_send makes the owned writes durable in each supported commit mode
# inherits: hd=python/honest-alerts/honest-alerts.hd::commit_send -> feature=specs/features/honest-alerts.feature::commit_send makes the owned writes durable in each supported commit mode
"""commit_send commits under legacy control and under autocommit=True."""

from honest_alerts import commit_send
from tx_harness import *

def probe_commit_send_each_mode():
    """commit_send commits under legacy control and under autocommit=True."""
    bad = []
    for name, kwargs in ALL_MODES:
        uri, keeper = database("none")
        conn = connect(uri, kwargs)
        conn.execute("BEGIN")
        conn.execute("INSERT INTO caller_rows VALUES ('owned')")
        result, raised = attempt(commit_send, conn)
        expect(bad, name, "raise", raised, None)
        expect(bad, name, "result", result, {"ok": True})
        expect(bad, name, "conn.in_transaction", conn.in_transaction, False)
        expect(bad, name, "row on conn", caller_rows(conn), 1)
        if not conn.in_transaction:
            expect(bad, name, "row read by a second connection", caller_rows(keeper), 1)
        conn.close()
        keeper.close()
    return bad


if __name__ == "__main__":
    failures = probe_commit_send_each_mode()
    for line in failures:
        print(line)
    raise SystemExit(1 if failures else 0)
