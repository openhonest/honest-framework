# scenario: end_session calls the last report door and answers its status
# inherits: hd=python/honest-mutation/honest-mutation.hd::end_session -> feature=specs/features/honest-mutation.feature::end_session calls the last report door and answers its status -> test=python/honest-mutation/conformance/probe_end_session_calls_the_last_report_door.py::probe_end_session_calls_the_last_report_door
"""end_session calls the last report door and answers its status."""

import honest_mutation.run as unit


def check(bad, label, got, expect):
    if got != expect:
        bad.append(f"{label}: got {got!r}, expected {expect!r}")


def probe_end_session_calls_the_last_report_door():
    bad, seen = [], []
    session, capture = {"session": "s"}, {"capture": "c"}
    real = unit.finish_report
    try:
        for status in (0, 1, 3):
            unit.finish_report = lambda *given, status=status: seen.append(given) or status
            check(bad, f"status {status}", unit.end_session(session, capture), status)
    finally:
        unit.finish_report = real
    check(bad, "finish_report received both, unchanged and in order", [[a is session, b is capture] for a, b in seen], [[True, True]] * 3)
    return bad
