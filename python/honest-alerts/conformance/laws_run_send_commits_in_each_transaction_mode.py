# scenario: run_send commits on real SQLite under legacy control and explicit driver autocommit
# inherits: hd=python/honest-alerts/honest-alerts.hd::run_send -> feature=specs/features/honest-alerts.feature::run_send commits on real SQLite under legacy control and explicit driver autocommit
"""run_send commits one delivery and its event in every supported mode and leaves no transaction open."""

from honest_alerts import run_send
from laws_run_send import _GIVEN
from tx_harness import *

def _send(conn, given):
    return attempt(lambda: run_send(**given, conn=conn))


def probe_run_send_commits_in_each_transaction_mode():
    """A SendResult of 1, both rows read by a second connection, one BEGIN then one COMMIT, nothing open."""
    bad = []
    for name, kwargs in ALL_MODES:
        uri, keeper = database("none")
        conn = connect(uri, kwargs)
        seen = watch(conn, ())
        result, raised = _send(conn, _GIVEN)
        expect(bad, name, "raise", raised, None)
        expect(bad, name, "result", result, {"delivered": 1})
        expect(bad, name, "transaction operations", [s for s in seen if s != "INSERT"], ["BEGIN", "COMMIT"])
        expect(bad, name, "conn.in_transaction", conn.in_transaction, False)
        conn.close()
        expect(bad, name, "committed (deliveries, events)", committed(keeper), (1, 1))
        keeper.close()
    return bad


if __name__ == "__main__":
    failures = probe_run_send_commits_in_each_transaction_mode()
    for line in failures:
        print(line)
    raise SystemExit(1 if failures else 0)
