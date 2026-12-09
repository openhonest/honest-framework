# scenario: build_capture lists the whole inventory even when the unchanged source did not pass
# inherits: hd=python/honest-mutation/honest-mutation.hd::build_capture -> feature=specs/features/honest-mutation.feature::build_capture lists the whole inventory even when the unchanged source did not pass
"""build_capture lists the whole inventory even when the unchanged source did not pass."""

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


def probe_build_capture_failed_baseline():
    bad = []
    unit = "honest-x/src/honest_x/b.py"
    got = build_capture(INVENTORY([CAND("L1"), CAND("L2")], [unit]), {}, {}, O("caught"), 1, None)
    CHECK(bad, "capture", got, {"baseline": "failed", "changes": [CHANGE("L1", "not_run"), CHANGE("L2", "not_run")], "gate_status": 1, "stopped": None, "unparsed": [unit]})
    return bad
