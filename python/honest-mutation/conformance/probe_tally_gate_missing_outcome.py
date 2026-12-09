# scenario: tally_gate fails a change that can run and has no outcome
# inherits: hd=python/honest-mutation/honest-mutation.hd::tally_gate -> feature=specs/features/honest-mutation.feature::tally_gate fails a change that can run and has no outcome
"""tally_gate fails a change that can run and has no outcome."""

from honest_mutation.run import tally_gate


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


def probe_tally_gate_missing_outcome():
    bad = []
    got = tally_gate(INVENTORY([CAND("L1"), CAND("L2")]), {0: O("caught")}, O("survived"), {"L2": "declared reason"}, None)
    CHECK(bad, "gate and total", (got["gate_status"], got["total"]), (1, 2))
    CHECK(bad, "in no list or count", (got["caught"], got["set_aside"], got["undeclared"], got["undecided"], got["unspliced"]), (1, 0, [], [], []))
    return bad
