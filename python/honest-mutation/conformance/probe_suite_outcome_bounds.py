# scenario: suite_outcome records bounds as undecided with their cause
# inherits: hd=python/honest-mutation/honest-mutation-capture.hd::suite_outcome -> feature=specs/features/honest-mutation.feature::suite_outcome records bounds as undecided with their cause -> test=python/honest-mutation/conformance/probe_suite_outcome_bounds.py::probe_suite_outcome_bounds
"""suite_outcome records bounds as undecided with their cause."""

from honest_mutation.capture import suite_outcome

def O(observation, cause):
    return {"observation": observation, "cause": cause}

_CASES = [
    ('alarm', {"ending": 'alarm', "errno": None}, O("undecided", "time_bound")),
    ('memory_error', {"ending": 'memory_error', "errno": None}, O("undecided", "memory_bound")),
]


def probe_suite_outcome_bounds():
    bad = []
    for name, given, expect in _CASES:
        got = suite_outcome(**given)
        if got != expect:
            bad.append(f"{name}: got {got!r}, expected {expect!r}")
    return bad
