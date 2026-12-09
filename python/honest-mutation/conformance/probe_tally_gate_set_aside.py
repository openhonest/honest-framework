# scenario: tally_gate sets aside only what the declaration excuses
# inherits: hd=python/honest-mutation/honest-mutation.hd::tally_gate -> feature=specs/features/honest-mutation.feature::tally_gate sets aside only what the declaration excuses
"""tally_gate sets aside only what the declaration excuses."""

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


def LINE(position, label, excused):
    return {"position": position, "line": f"compare  {label}", "excused": excused}


def probe_tally_gate_set_aside():
    bad = []
    labels = ["Lsurvivor", "Ltime", "Lmemory", "Lstorage", "Lharness"]
    outcomes = {0: O("survived"), 1: O("undecided", "time_bound"), 2: O("undecided", "memory_bound"), 3: O("undecided", "storage_bound"), 4: O("undecided", "harness_fault")}
    got = tally_gate(INVENTORY([CAND(label) for label in labels]), outcomes, O("survived"), {label: "declared reason" for label in labels}, None)
    CHECK(bad, "set aside counts the survivor only", got["set_aside"], 1)
    CHECK(bad, "undecided", got["undecided"], [LINE(1, "Ltime", True), LINE(2, "Lmemory", True), LINE(3, "Lstorage", False), LINE(4, "Lharness", False)])
    CHECK(bad, "undeclared", got["undeclared"], [])
    CHECK(bad, "gate", got["gate_status"], 1)
    return bad
