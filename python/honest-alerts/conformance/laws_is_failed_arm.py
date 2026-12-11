# scenario: is_failed_arm recognizes the shared {detail} failure arm of a write-outcome union
# inherits: hd=python/honest-alerts/honest-alerts-pure.hd::is_failed_arm -> feature=specs/features/honest-alerts.feature::is_failed_arm recognizes the shared {detail} failure arm of a write-outcome union
"""honest-alerts law for the pure recognizer is_failed_arm (honest-alerts.hd; feature subject
is_failed_arm).

The scenario fixes one recognizer over the shared `{detail}` failure-arm shape used by both
write_delivery's `DeliveryWriteOk | DeliveryWriteFailed` return and commit_send's
`CommitOk | CommitFailed` return. The two failure arms (DeliveryWriteFailed, CommitFailed) are one
record shape -- a dict carrying a single `detail` string, the database error from a refused or failed
delivery-row insert or commit -- and the two ok arms (DeliveryWriteOk, CommitOk) are one record shape
carrying a single `ok` bool. is_failed_arm returns True for the `{detail}` failure arm and False for
the `{ok}` ok arm and for anything that is neither. This is the write-outcome peer of how
honest-observe's is_sequence_read_failed recognizes the SequenceReadFailed arm of a value|failure
union, and of how honest-type's is_fault recognizes the Fault arm of a value|Fault union; the .hd note
records that is_fault keys off the reserved is_err tag and so does NOT recognize these
honest-alerts-local arms, so the recognizer is declared locally in honest-alerts.

The recognizer is pure: a shape test, no world, no fault. So this law calls the REAL function
honest_alerts.is_failed_arm directly with plain-data arm literals matching the .hd shapes; nothing is
mocked and no I/O runs.

Cases are data. At least one case pins a literal non-trivial output: a DeliveryWriteFailed record
{"detail": "no such table: alert_deliveries"} and a CommitFailed record {"detail": "disk I/O error"}
must each map to True, while the DeliveryWriteOk/CommitOk record {"ok": True} and the non-arm values
(a plain dict, None) must map to False. A stub body `return False` passes every False row but FAILS
both failure-arm True rows; a stub body `return True` fails every False row. So no empty/constant stub
can pass this probe -- it is not vacuous.
"""

import honest_alerts as HA


# Each row: the value handed to the recognizer, and the bool it must return.
_CASES = [
    # the failure arm -- DeliveryWriteFailed's record shape: a dict carrying a `detail` string, the
    # database error a refused or failed delivery-row insert reports. Must be recognized True.
    {"given": {"value": {"detail": "no such table: alert_deliveries"}}, "expect": True},
    # the failure arm -- CommitFailed's record shape: same `{detail}` shape, the database error a
    # refused or failed commit reports. Must be recognized True.
    {"given": {"value": {"detail": "disk I/O error"}}, "expect": True},
    # the success arm -- DeliveryWriteOk's record shape, a dict carrying `ok` true. Must be False.
    {"given": {"value": {"ok": True}}, "expect": False},
    # the success arm -- CommitOk's record shape, the same `{ok}` shape. Must be False.
    {"given": {"value": {"ok": True}}, "expect": False},
    # an ambiguous value carrying BOTH a str `detail` AND an `ok` key: NOT a clean failure arm,
    # because `ok` is present (the failure arm carries detail and no ok). This is the
    # "anything else -> False" clause. It pins that the recognizer tests for the `ok` key by that
    # exact name: a recognizer that checked for some other key (e.g. a blanked "") would see no ok
    # and wrongly return True, so this row fixes the key name, not just the shape.
    {"given": {"value": {"detail": "x", "ok": True}}, "expect": False},
    # non-arm values -- neither a `{detail}` failure arm nor an `{ok}` ok arm. Must be False.
    {"given": {"value": {}}, "expect": False},
    {"given": {"value": None}, "expect": False},
    # rollback_send's two arms: RollbackFailed is the {detail} failure arm, RollbackOutcome is not.
    {"given": {"value": {"detail": "not authorized"}}, "expect": True},
    {"given": {"value": {"rolled_back": True}}, "expect": False},
]


def probe_is_failed_arm():
    """is_failed_arm returns True for a {detail} failure arm (DeliveryWriteFailed or CommitFailed) and False for an {ok} ok arm (DeliveryWriteOk or CommitOk) and for anything else."""
    bad = []
    for case in _CASES:
        got = HA.is_failed_arm(**case["given"])
        if got != case["expect"]:
            bad.append(
                f"is_failed_arm({case['given']}) -> {got!r}, expected {case['expect']!r}"
            )
    return bad
