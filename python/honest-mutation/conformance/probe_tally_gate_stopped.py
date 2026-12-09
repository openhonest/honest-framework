# scenario: tally_gate fails a stopped run that no declaration excuses
# inherits: hd=python/honest-mutation/honest-mutation.hd::tally_gate -> feature=specs/features/honest-mutation.feature::tally_gate fails a stopped run that no declaration excuses
"""tally_gate fails a stopped run that no declaration excuses."""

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


def probe_tally_gate_stopped():
    bad = []
    inventory = INVENTORY([CAND("L1")])
    CHECK(bad, "control, not stopped", tally_gate(inventory, {0: O("caught")}, O("survived"), {"L1": "declared reason"}, None)["gate_status"], 0)
    CHECK(bad, "stopped", tally_gate(inventory, {0: O("caught")}, O("survived"), {"L1": "declared reason"}, "harness_fault")["gate_status"], 1)
    return bad
