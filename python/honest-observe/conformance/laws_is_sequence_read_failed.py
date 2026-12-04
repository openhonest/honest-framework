# scenario: is_sequence_read_failed
"""honest-observe law for the pure recognizer is_sequence_read_failed (honest-observe.hd; feature
subject is_sequence_read_failed).

The scenario fixes the recognizer's two arms of next_sequence's `int | SequenceReadFailed` return:
it returns True when the value is a SequenceReadFailed -- the failure arm, whose record shape is a
dict carrying a `detail` string (the database error from a failed per-aggregate sequence read) -- and
False when the value is the plain int success arm (0, 1, 42). This is the read-side peer of how
honest-type's is_fault recognizes the Fault arm of a value | Fault union; the .hd note records that
is_fault keys off the reserved is_err tag and does NOT recognize this honest-observe-local arm, so the
recognizer is declared locally here.

The recognizer is pure: a shape test, no world, no fault. So this law calls the REAL function
honest_observe.is_sequence_read_failed directly with data rows; nothing is mocked.

Cases are data. At least one case pins a literal non-trivial output: a SequenceReadFailed record
{"detail": "no such table: honest_event_log"} must map to True, and the plain ints 0, 1, 42 must map
to False. A stub body `return False` (or the identity-False shape test) passes every int row but FAILS
the SequenceReadFailed-True row; a stub body `return True` fails every int row. So no empty/constant
stub can pass this probe -- it is not vacuous.
"""

import honest_observe as HO


# Each row: the value handed to the recognizer, and the bool it must return.
_CASES = [
    # the failure arm -- SequenceReadFailed's record shape: a dict carrying a `detail` string, the
    # database error a failed per-aggregate sequence read reports. Must be recognized True.
    {"given": {"value": {"detail": "no such table: honest_event_log"}}, "expect": True},
    {"given": {"value": {"detail": "database is locked"}}, "expect": True},
    # the success arm -- a plain int. Must be recognized False.
    {"given": {"value": 0}, "expect": False},
    {"given": {"value": 1}, "expect": False},
    {"given": {"value": 42}, "expect": False},
]


def probe_is_sequence_read_failed():
    """is_sequence_read_failed returns True for a SequenceReadFailed record and False for a plain int."""
    bad = []
    for case in _CASES:
        got = HO.is_sequence_read_failed(**case["given"])
        if got != case["expect"]:
            bad.append(
                f"is_sequence_read_failed({case['given']}) -> {got!r}, expected {case['expect']!r}"
            )
    return bad
