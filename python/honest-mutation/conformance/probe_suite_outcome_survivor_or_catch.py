# scenario: suite_outcome tells a survivor from a catch
# inherits: hd=python/honest-mutation/honest-mutation-capture.hd::suite_outcome -> feature=specs/features/honest-mutation.feature::suite_outcome tells a survivor from a catch -> test=python/honest-mutation/conformance/probe_suite_outcome_survivor_or_catch.py::probe_suite_outcome_survivor_or_catch
"""suite_outcome tells a survivor from a catch."""

from honest_mutation.capture import suite_outcome

def O(observation, cause):
    return {"observation": observation, "cause": cause}

_CASES = [
    ('returned', {"ending": 'returned', "errno": None}, O("survived", None)),
    ('exit_zero', {"ending": 'exit_zero', "errno": None}, O("survived", None)),
    ('exit_nonzero', {"ending": 'exit_nonzero', "errno": None}, O("caught", None)),
    ('suite_exception', {"ending": 'suite_exception', "errno": None}, O("caught", None)),
]


def probe_suite_outcome_survivor_or_catch():
    bad = []
    for name, given, expect in _CASES:
        got = suite_outcome(**given)
        if got != expect:
            bad.append(f"{name}: got {got!r}, expected {expect!r}")
    return bad
