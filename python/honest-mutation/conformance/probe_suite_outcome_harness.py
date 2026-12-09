# scenario: suite_outcome never counts a worker or cleanup failure as caught
# inherits: hd=python/honest-mutation/honest-mutation-capture.hd::suite_outcome -> feature=specs/features/honest-mutation.feature::suite_outcome never counts a worker or cleanup failure as caught -> test=python/honest-mutation/conformance/probe_suite_outcome_harness.py::probe_suite_outcome_harness
"""suite_outcome never counts a worker or cleanup failure as caught."""

from honest_mutation.capture import suite_outcome

def O(observation, cause):
    return {"observation": observation, "cause": cause}

_CASES = [
    ('worker_exception', {"ending": 'worker_exception', "errno": None}, O("undecided", "harness_fault")),
    ('cleanup_failed', {"ending": 'cleanup_failed', "errno": None}, O("undecided", "harness_fault")),
]


def probe_suite_outcome_harness():
    bad = []
    for name, given, expect in _CASES:
        got = suite_outcome(**given)
        if got != expect:
            bad.append(f"{name}: got {got!r}, expected {expect!r}")
    return bad
