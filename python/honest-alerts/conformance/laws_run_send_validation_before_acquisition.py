# scenario: run_send returns a validation fault before acquiring a transaction
# inherits: hd=python/honest-alerts/honest-alerts.hd::run_send -> feature=specs/features/honest-alerts.feature::run_send returns a validation fault before acquiring a transaction
"""A build_message Fault returns before begin_send, even inside a caller transaction."""

from honest_alerts import run_send
from laws_run_send import _GIVEN
from tx_harness import *

def _send(conn, given):
    return attempt(lambda: run_send(**given, conn=conn))


def probe_run_send_validation_before_acquisition():
    """unregistered_message_type, not transaction_active; nothing written and the caller transaction stays open."""
    bad = []
    for name, kwargs in ALL_MODES:
        uri, keeper = database("none")
        conn = connect(uri, kwargs)
        hold_caller_row(conn, kwargs)
        seen = watch(conn, ())
        result, raised = _send(conn, {**_GIVEN, "message_type": "order.never_registered"})
        expect(bad, name, "raise", raised, None)
        result = result or {}
        expect(bad, name, "(code, category)", (result.get("code"), result.get("category")), ("unregistered_message_type", "client"))
        expect(bad, name, "inserts and transaction operations", list(seen), [])
        expect(bad, name, "conn.in_transaction", conn.in_transaction, True)
        conn.close()
        expect(bad, name, "committed (deliveries, events)", committed(keeper), (0, 0))
        keeper.close()
    return bad


if __name__ == "__main__":
    failures = probe_run_send_validation_before_acquisition()
    for line in failures:
        print(line)
    raise SystemExit(1 if failures else 0)
