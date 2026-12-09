# scenario: suite_outcome never counts a fixture fault as caught
# inherits: hd=python/honest-mutation/honest-mutation-capture.hd::suite_outcome -> feature=specs/features/honest-mutation.feature::suite_outcome never counts a fixture fault as caught -> test=python/honest-mutation/conformance/probe_suite_outcome_fixture_fault.py::probe_suite_outcome_fixture_fault
"""suite_outcome never counts a fixture fault as caught."""

from honest_mutation.capture import suite_outcome

_CASES = [
    ('fixture_fault with no number', {"ending": 'fixture_fault', "errno": None}, {"observation": "undecided", "cause": "harness_fault"}),
]


def probe_suite_outcome_fixture_fault():
    bad = []
    for name, given, expect in _CASES:
        got = suite_outcome(**given)
        if got != expect:
            bad.append(f"{name}: got {got!r}, expected {expect!r}")
    return bad
