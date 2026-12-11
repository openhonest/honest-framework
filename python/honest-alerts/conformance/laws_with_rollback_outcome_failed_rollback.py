# scenario: with_rollback_outcome keeps the triggering evidence and adds the rollback reason
# inherits: hd=python/honest-alerts/honest-alerts-pure.hd::with_rollback_outcome -> feature=specs/features/honest-alerts.feature::with_rollback_outcome keeps the triggering evidence and adds the rollback reason
"""A failed rollback is added beside the triggering evidence."""

import copy

from honest_alerts import alerts_fault
from honest_alerts.pure import with_rollback_outcome

_FAULTS = [
    alerts_fault("delivery_write_failed", "m1", "server", {"message_id": "id-1", "detail": "delivery-row write blocked"}),
    alerts_fault("append_failed", "m2", "server", {"message_id": "id-2", "observe": "event_append_failed", "observe_detail": {"stage": "sequence_read"}}),
    alerts_fault("commit_failed", "m3", "server", {"message_id": "id-3", "detail": "FOREIGN KEY constraint failed"}),
]


def probe_with_rollback_outcome_failed_rollback():
    """Same code, message and category; every detail key plus rollback; the input unchanged."""
    bad = []
    for fault in _FAULTS:
        before = copy.deepcopy(fault)
        wanted = {**before, "detail": {**before["detail"], "rollback": "disk I/O error"}}
        got = with_rollback_outcome(fault, {"detail": "disk I/O error"})
        if got != wanted:
            bad.append(f"{before['code']}: got {got!r}, expected {wanted!r}")
        if fault != before:
            bad.append(f"{before['code']}: the input fault changed to {fault!r}")
    return bad


if __name__ == "__main__":
    failures = probe_with_rollback_outcome_failed_rollback()
    for line in failures:
        print(line)
    raise SystemExit(1 if failures else 0)
