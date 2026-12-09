# scenario: capture_run keeps one entry per candidate by position
# inherits: hd=python/honest-mutation/honest-mutation-capture.hd::capture_run -> feature=specs/features/honest-mutation.feature::capture_run keeps one entry per candidate by position -> test=python/honest-mutation/conformance/probe_capture_run_by_position.py::probe_capture_run_by_position
"""capture_run keeps one entry per candidate by position."""

from honest_mutation.capture import capture_run

def O(observation, cause):
    return {"observation": observation, "cause": cause}

def C(**changed):
    return {"unit": "honest-x/src/honest_x/a.py", "change_kind": "kind_a", "location": "loc-a", "original": "aa", "replacement": "bb", "label": "label-a", "span": {"start_byte": 3, "end_byte": 5}, "splice": None, **changed}


def E(observation, cause, **changed):
    candidate = C(**changed)
    return {**{key: value for key, value in candidate.items() if key != "splice"}, "observation": observation, "cause": cause, "law": None}

_CASES = [
    ('interrupted run with an unparsed unit', {"baseline": 'passed', "candidates": [C(label="same"), C(label="same", unit="b.py"), C(label="other")], "outcomes": {0: O("caught", None), 1: O("survived", None)}, "laws": {}, "unparsed": ["c.py"], "gate_status": 1, "stopped": 'interrupted'}, {"baseline": 'passed', "changes": [E("caught", None, label="same"), E("survived", None, label="same", unit="b.py"), E("not_run", None, label="other")], "gate_status": 1, "stopped": 'interrupted', "unparsed": ["c.py"]}),
    ('a gap in the middle keeps positions', {"baseline": 'passed', "candidates": [C(label="same"), C(label="same", unit="b.py"), C(label="other")], "outcomes": {2: O("caught", None), 0: O("survived", None)}, "laws": {}, "unparsed": [], "gate_status": 0, "stopped": None}, {"baseline": 'passed', "changes": [E("survived", None, label="same"), E("not_run", None, label="same", unit="b.py"), E("caught", None, label="other")], "gate_status": 0, "stopped": None, "unparsed": []}),
]


def probe_capture_run_by_position():
    bad = []
    for name, given, expect in _CASES:
        got = capture_run(**given)
        if got != expect:
            bad.append(f"{name}: got {got!r}, expected {expect!r}")
    return bad
