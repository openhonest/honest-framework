# scenario: capture_run reads laws by position
# inherits: hd=python/honest-mutation/honest-mutation-capture.hd::capture_run -> feature=specs/features/honest-mutation.feature::capture_run reads laws by position -> test=python/honest-mutation/conformance/probe_capture_run_reads_laws_by_position.py::probe_capture_run_reads_laws_by_position
"""capture_run reads laws by position."""

from honest_mutation.capture import capture_run

def O(observation, cause):
    return {"observation": observation, "cause": cause}

def C(**changed):
    return {"unit": "honest-x/src/honest_x/a.py", "change_kind": "kind_a", "location": "loc-a", "original": "aa", "replacement": "bb", "label": "label-a", "span": {"start_byte": 3, "end_byte": 5}, "splice": None, **changed}


def E(observation, cause, law, **changed):
    candidate = C(**changed)
    return {**{key: value for key, value in candidate.items() if key != "splice"}, "observation": observation, "cause": cause, "law": law}

def run(candidates, outcomes, laws):
    return capture_run(baseline='passed', candidates=candidates, outcomes=outcomes, laws=laws, unparsed=[], gate_status=1, stopped=None)


def result(changes):
    return {"baseline": 'passed', "changes": changes, "gate_status": 1, "stopped": None, "unparsed": []}


TWO = [C(label="same"), C(label="same")]
CAUGHT = {0: O("caught", None), 1: O("caught", None)}
_CASES = [
    ('position 0 names a law, position 1 has none', run(TWO, CAUGHT, {0: "law_a"}), result([E("caught", None, "law_a", label="same"), E("caught", None, None, label="same")])),
    ('position 1 names a law, position 0 has none', run(TWO, CAUGHT, {1: "law_b"}), result([E("caught", None, None, label="same"), E("caught", None, "law_b", label="same")])),
    ('each position keeps its own law', run(TWO, CAUGHT, {0: "law_a", 1: "law_b"}), result([E("caught", None, "law_a", label="same"), E("caught", None, "law_b", label="same")])),
    ('a law at a survived position is not kept', run(TWO, {0: O("survived", None), 1: O("caught", None)}, {0: "law_a", 1: "law_b"}), result([E("survived", None, None, label="same"), E("caught", None, "law_b", label="same")])),
]


def probe_capture_run_reads_laws_by_position():
    bad = []
    for name, got, expect in _CASES:
        if got != expect:
            bad.append(f"{name}: got {got!r}, expected {expect!r}")
    return bad
