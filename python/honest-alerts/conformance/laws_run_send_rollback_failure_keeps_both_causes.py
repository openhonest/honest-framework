# scenario: run_send preserves the triggering fault and the rollback evidence when rollback fails
# inherits: hd=python/honest-alerts/honest-alerts.hd::run_send -> feature=specs/features/honest-alerts.feature::run_send preserves the triggering fault and the rollback evidence when rollback fails
"""When sqlite refuses the ROLLBACK, run_send returns the triggering Fault with the rollback error added."""

from honest_alerts import run_send
from laws_run_send import _GIVEN
from tx_harness import *

def _send(conn, given):
    return attempt(lambda: run_send(**given, conn=conn))

def _is_id(value):
    return isinstance(value, str) and len(value) == 36 and value[14] == "7"

# (trigger, triggering code, the words of its message, the detail keys it keeps, the cause text, the detail key holding the cause)
_TRIGGERS = [
    ("delivery", "delivery_write_failed", "delivery-row write", ["detail", "message_id"], "delivery-row write blocked", "detail"),
    ("append", "append_failed", "alert.sent append", ["message_id", "observe", "observe_detail"], "event-log append blocked", "observe_detail"),
    ("commit", "commit_failed", "transaction commit failed", ["detail", "message_id"], "FOREIGN KEY constraint failed", "detail"),
]


def probe_run_send_rollback_failure_keeps_both_causes():
    """Code, message, category and every triggering detail key survive; detail.rollback is the driver error."""
    bad = []
    for mode, kwargs in ALL_MODES:
        for blocker, code, words, keys, cause, cause_key in _TRIGGERS:
            name = f"{code}, {mode}"
            uri, keeper = database(blocker)
            conn = connect(uri, kwargs)
            seen = watch(conn, ("ROLLBACK",))
            result, raised = _send(conn, _GIVEN)
            expect(bad, name, "raise", raised, None)
            result = result or {}
            expect(bad, name, "(code, category)", (result.get("code"), result.get("category")), (code, "server"))
            if words not in str(result.get("message")):
                bad.append(f"{name}: message -> {result.get('message')!r}, expected the triggering message")
            detail = result.get("detail") or {}
            expect(bad, name, "detail keys", sorted(detail), sorted(keys + ["rollback"]))
            expect(bad, name, "detail.rollback", detail.get("rollback"), "not authorized")
            if cause not in str(detail.get(cause_key)) or not _is_id(detail.get("message_id")):
                bad.append(f"{name}: detail -> {detail!r}, expected the cause {cause!r} and the message id")
            operations = [s for s in seen if s != "INSERT"]
            wanted = ["BEGIN", "COMMIT", "ROLLBACK"] if blocker == "commit" else ["BEGIN", "ROLLBACK"]
            expect(bad, name, "transaction operations", operations, wanted)
            conn.close()
            expect(bad, name, "committed (deliveries, events)", committed(keeper), (0, 0))
            keeper.close()
    return bad


if __name__ == "__main__":
    failures = probe_run_send_rollback_failure_keeps_both_causes()
    for line in failures:
        print(line)
    raise SystemExit(1 if failures else 0)
