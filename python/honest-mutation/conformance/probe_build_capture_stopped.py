# scenario: build_capture passes an explicit stop to the capture unchanged
# inherits: hd=python/honest-mutation/honest-mutation.hd::build_capture -> feature=specs/features/honest-mutation.feature::build_capture passes an explicit stop to the capture unchanged
"""build_capture passes an explicit stop to the capture unchanged."""

from honest_mutation.run import build_capture


def O(observation, cause=None):
    return {"observation": observation, "cause": cause}


def CHECK(bad, name, got, expect):
    if got != expect:
        bad.append(f"{name}: got {got!r}, expected {expect!r}")


def JOB(position):
    return {"position": position, "fqmn": "honest_x.a", "path": "honest-x/src/honest_x/a.py", "source": f"x = {position}\n"}


def CAND(label, splice=None):
    return {"unit": "honest-x/src/honest_x/a.py", "change_kind": "compare", "location": "a.py:1", "original": "<", "replacement": "<=", "label": label, "span": {"start_byte": 1, "end_byte": 2}, "splice": splice}


def INVENTORY(candidates, unparsed=()):
    jobs = [JOB(position) for position, candidate in enumerate(candidates) if candidate["splice"] is None]
    return {"candidates": candidates, "jobs": jobs, "unparsed": list(unparsed)}


def CHANGE(label, observation, cause=None):
    kept = {key: value for key, value in CAND(label).items() if key != "splice"}
    return {**kept, "observation": observation, "cause": cause, "law": None}


def probe_build_capture_stopped():
    bad = []
    got = build_capture(INVENTORY([CAND("L1"), CAND("L2")]), {0: O("caught"), 1: O("caught")}, {}, O("survived"), 1, "harness_fault")
    CHECK(bad, "capture", got, {"baseline": "passed", "changes": [CHANGE("L1", "caught"), CHANGE("L2", "caught")], "gate_status": 1, "stopped": "harness_fault", "unparsed": []})
    return bad
