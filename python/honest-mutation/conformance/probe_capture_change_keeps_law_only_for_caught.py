# scenario: capture_change keeps the law only for caught
# inherits: hd=python/honest-mutation/honest-mutation-capture.hd::capture_change -> feature=specs/features/honest-mutation.feature::capture_change keeps the law only for caught -> test=python/honest-mutation/conformance/probe_capture_change_keeps_law_only_for_caught.py::probe_capture_change_keeps_law_only_for_caught
"""capture_change keeps the law only for caught."""

from honest_mutation.capture import capture_change

def O(observation, cause):
    return {"observation": observation, "cause": cause}

def C(**changed):
    return {"unit": "honest-x/src/honest_x/a.py", "change_kind": "kind_a", "location": "loc-a", "original": "aa", "replacement": "bb", "label": "label-a", "span": {"start_byte": 3, "end_byte": 5}, "splice": None, **changed}


def E(observation, cause, law, **changed):
    candidate = C(**changed)
    return {**{key: value for key, value in candidate.items() if key != "splice"}, "observation": observation, "cause": cause, "law": law}

_CASES = [
    ('caught keeps the law', {"candidate": C(), "outcome": O("caught", None), "law": "law_a"}, E("caught", None, "law_a")),
    ('caught without a law', {"candidate": C(), "outcome": O("caught", None), "law": None}, E("caught", None, None)),
    ('survived drops the law', {"candidate": C(), "outcome": O("survived", None), "law": "law_a"}, E("survived", None, None)),
    ('undecided drops the law', {"candidate": C(), "outcome": O("undecided", "harness_fault"), "law": "law_a"}, E("undecided", "harness_fault", None)),
    ('not_run drops the law', {"candidate": C(), "outcome": None, "law": "law_a"}, E("not_run", None, None)),
    ('an unspliced candidate with a caught outcome drops the law', {"candidate": C(splice=O("unspliced", "no_change")), "outcome": O("caught", None), "law": "law_a"}, E("unspliced", "no_change", None)),
]


def probe_capture_change_keeps_law_only_for_caught():
    bad = []
    for name, given, expect in _CASES:
        got = capture_change(**given)
        if got != expect:
            bad.append(f"{name}: got {got!r}, expected {expect!r}")
    return bad
