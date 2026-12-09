# scenario: capture_run keeps the inventory when the baseline did not pass
# inherits: hd=python/honest-mutation/honest-mutation-capture.hd::capture_run -> feature=specs/features/honest-mutation.feature::capture_run keeps the inventory when the baseline did not pass -> test=python/honest-mutation/conformance/probe_capture_run_failed_baseline.py::probe_capture_run_failed_baseline
"""capture_run keeps the inventory when the baseline did not pass."""

from honest_mutation.capture import capture_run

def O(observation, cause):
    return {"observation": observation, "cause": cause}

def C(**changed):
    return {"unit": "honest-x/src/honest_x/a.py", "change_kind": "kind_a", "location": "loc-a", "original": "aa", "replacement": "bb", "label": "label-a", "span": {"start_byte": 3, "end_byte": 5}, "splice": None, **changed}


def E(observation, cause, **changed):
    candidate = C(**changed)
    return {**{key: value for key, value in candidate.items() if key != "splice"}, "observation": observation, "cause": cause, "law": None}

_CASES = [
    ('failed baseline', {"baseline": 'failed', "candidates": [C(), C(label="label-b")], "outcomes": {}, "laws": {}, "unparsed": [], "gate_status": 1, "stopped": None}, {"baseline": 'failed', "changes": [E("not_run", None), E("not_run", None, label="label-b")], "gate_status": 1, "stopped": None, "unparsed": []}),
    ('no inventory at all', {"baseline": 'undecided', "candidates": [], "outcomes": {}, "laws": {}, "unparsed": ["c.py", "d.py"], "gate_status": 1, "stopped": None}, {"baseline": 'undecided', "changes": [], "gate_status": 1, "stopped": None, "unparsed": ["c.py", "d.py"]}),
]


def probe_capture_run_failed_baseline():
    bad = []
    for name, given, expect in _CASES:
        got = capture_run(**given)
        if got != expect:
            bad.append(f"{name}: got {got!r}, expected {expect!r}")
    return bad
