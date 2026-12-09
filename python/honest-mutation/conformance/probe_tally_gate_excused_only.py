# scenario: tally_gate passes a run whose only misses are excused
# inherits: hd=python/honest-mutation/honest-mutation.hd::tally_gate -> feature=specs/features/honest-mutation.feature::tally_gate passes a run whose only misses are excused
"""tally_gate passes a run whose only misses are excused."""

from honest_mutation.run import tally_gate


def O(observation, cause=None):
    return {"observation": observation, "cause": cause}


def CHECK(bad, name, got, expect):
    if got != expect:
        bad.append(f"{name}: got {got!r}, expected {expect!r}")


def JOB(position):
    return {"position": position, "fqmn": "honest_x.a", "path": "honest-x/src/honest_x/a.py", "source": f"x = {position}\n"}


def CAND(label, start, splice=None):
    return {"unit": "honest-x/src/honest_x/a.py", "change_kind": "compare", "location": "a.py:1", "original": "<", "replacement": "<=", "label": label, "span": {"start_byte": start, "end_byte": start + 1}, "splice": splice}


def INVENTORY(candidates, unparsed=()):
    jobs = [JOB(position) for position, candidate in enumerate(candidates) if candidate["splice"] is None]
    return {"candidates": candidates, "jobs": jobs, "unparsed": list(unparsed)}


def probe_tally_gate_excused_only():
    bad = []
    labels = ["Lsurvivor", "Ltime", "Lmemory", "Lcaught"]
    outcomes = {0: O("survived"), 1: O("undecided", "time_bound"), 2: O("undecided", "memory_bound"), 3: O("caught")}
    got = tally_gate(INVENTORY([CAND(label, start) for start, label in enumerate(labels)]), outcomes, O("survived"), {label: "declared reason" for label in labels[:3]}, None)
    CHECK(bad, "gate", got["gate_status"], 0)
    CHECK(bad, "undecided", got["undecided"], [{"position": 1, "line": "compare  Ltime", "excused": True}, {"position": 2, "line": "compare  Lmemory", "excused": True}])
    CHECK(bad, "counts", (got["total"], got["caught"], got["set_aside"]), (4, 1, 1))
    return bad
