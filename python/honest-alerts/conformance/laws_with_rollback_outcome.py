# scenario: with_rollback_outcome
# inherits: hd=python/honest-alerts/honest-alerts-pure.hd::with_rollback_outcome -> feature=specs/features/honest-alerts.feature::with_rollback_outcome
"""with_rollback_outcome is a pure join that mutates neither input."""

import copy

from honest_alerts import alerts_fault
from honest_alerts.pure import with_rollback_outcome

_FAULTS = [
    alerts_fault("delivery_write_failed", "m1", "server", {"message_id": "id-1", "detail": "delivery-row write blocked"}),
    alerts_fault("append_failed", "m2", "server", {"message_id": "id-2", "observe": "event_append_failed", "observe_detail": {"stage": "sequence_read"}}),
    alerts_fault("commit_failed", "m3", "server", {"message_id": "id-3", "detail": "FOREIGN KEY constraint failed"}),
]


def probe_with_rollback_outcome():
    """Both arms: equal inputs give equal answers, and neither input changes."""
    bad = []
    for fault in _FAULTS:
        for rolled in ({"rolled_back": True}, {"detail": "not authorized"}):
            before = copy.deepcopy((fault, rolled))
            first = with_rollback_outcome(fault, rolled)
            second = with_rollback_outcome(fault, rolled)
            expected = fault if "rolled_back" in rolled else {**fault, "detail": {**fault["detail"], "rollback": "not authorized"}}
            if first != expected or second != expected:
                bad.append(f"{fault['code']} {rolled}: got {first!r} then {second!r}, expected {expected!r}")
            if (fault, rolled) != before:
                bad.append(f"{fault['code']} {rolled}: an input changed to {(fault, rolled)!r}")
    return bad


if __name__ == "__main__":
    failures = probe_with_rollback_outcome()
    for line in failures:
        print(line)
    raise SystemExit(1 if failures else 0)
