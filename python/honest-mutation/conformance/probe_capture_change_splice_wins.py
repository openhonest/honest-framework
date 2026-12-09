# scenario: capture_change lets the splice outcome win and marks an unstarted change not_run
# inherits: hd=python/honest-mutation/honest-mutation-capture.hd::capture_change -> feature=specs/features/honest-mutation.feature::capture_change lets the splice outcome win and marks an unstarted change not_run -> test=python/honest-mutation/conformance/probe_capture_change_splice_wins.py::probe_capture_change_splice_wins
"""capture_change lets the splice outcome win and marks an unstarted change not_run."""

from honest_mutation.capture import capture_change

def O(observation, cause):
    return {"observation": observation, "cause": cause}

def C(**changed):
    return {"unit": "honest-x/src/honest_x/a.py", "change_kind": "kind_a", "location": "loc-a", "original": "aa", "replacement": "bb", "label": "label-a", "span": {"start_byte": 3, "end_byte": 5}, "splice": None, **changed}


def E(observation, cause, **changed):
    candidate = C(**changed)
    return {**{key: value for key, value in candidate.items() if key != "splice"}, "observation": observation, "cause": cause, "law": None}

_CASES = [
    ('splice beats a caught run', {"candidate": C(splice=O("unspliced", "no_change")), "outcome": O("caught", None), "law": None}, E("unspliced", "no_change")),
    ('splice with no run', {"candidate": C(splice=O("unspliced", "no_change")), "outcome": None, "law": None}, E("unspliced", "no_change")),
    ('unstarted change', {"candidate": C(), "outcome": None, "law": None}, E("not_run", None)),
]


def probe_capture_change_splice_wins():
    bad = []
    for name, given, expect in _CASES:
        got = capture_change(**given)
        if got != expect:
            bad.append(f"{name}: got {got!r}, expected {expect!r}")
    return bad
