# scenario: with_rollback_outcome returns the triggering fault unchanged after a successful rollback
# inherits: hd=python/honest-alerts/honest-alerts-pure.hd::with_rollback_outcome -> feature=specs/features/honest-alerts.feature::with_rollback_outcome returns the triggering fault unchanged after a successful rollback
"""A successful rollback adds nothing."""

import copy

from honest_alerts import alerts_fault
from honest_alerts.pure import with_rollback_outcome

_FAULTS = [
    alerts_fault("delivery_write_failed", "m1", "server", {"message_id": "id-1", "detail": "delivery-row write blocked"}),
    alerts_fault("append_failed", "m2", "server", {"message_id": "id-2", "observe": "event_append_failed", "observe_detail": {"stage": "sequence_read"}}),
    alerts_fault("commit_failed", "m3", "server", {"message_id": "id-3", "detail": "FOREIGN KEY constraint failed"}),
]


def probe_with_rollback_outcome_successful_rollback():
    """The fault comes back unchanged with no detail.rollback key."""
    bad = []
    for fault in _FAULTS:
        wanted = copy.deepcopy(fault)
        got = with_rollback_outcome(fault, {"rolled_back": True})
        if got != wanted or "rollback" in got["detail"]:
            bad.append(f"{wanted['code']}: got {got!r}, expected {wanted!r}")
    return bad


if __name__ == "__main__":
    failures = probe_with_rollback_outcome_successful_rollback()
    for line in failures:
        print(line)
    raise SystemExit(1 if failures else 0)
