# scenario: capture_change copies the candidate and takes the run outcome
# inherits: hd=python/honest-mutation/honest-mutation-capture.hd::capture_change -> feature=specs/features/honest-mutation.feature::capture_change copies the candidate and takes the run outcome -> test=python/honest-mutation/conformance/probe_capture_change_copies.py::probe_capture_change_copies
"""capture_change copies the candidate and takes the run outcome."""

from honest_mutation.capture import capture_change

def O(observation, cause):
    return {"observation": observation, "cause": cause}

def C(**changed):
    return {"unit": "honest-x/src/honest_x/a.py", "change_kind": "kind_a", "location": "loc-a", "original": "aa", "replacement": "bb", "label": "label-a", "span": {"start_byte": 3, "end_byte": 5}, "splice": None, **changed}


def E(observation, cause, **changed):
    candidate = C(**changed)
    return {**{key: value for key, value in candidate.items() if key != "splice"}, "observation": observation, "cause": cause, "law": None}

_CASES = [
    ('caught', {"candidate": C(), "outcome": O("caught", None), "law": None}, E("caught", None)),
    ('survived, unlocated', {"candidate": C(location=None, span=None), "outcome": O("survived", None), "law": None}, E("survived", None, location=None, span=None)),
    ('undecided cause is copied', {"candidate": C(), "outcome": O("undecided", "harness_fault"), "law": None}, E("undecided", "harness_fault")),
]


def probe_capture_change_copies():
    bad = []
    for name, given, expect in _CASES:
        got = capture_change(**given)
        if got != expect:
            bad.append(f"{name}: got {got!r}, expected {expect!r}")
    return bad
