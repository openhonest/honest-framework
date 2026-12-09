# scenario: tally_gate fails the gate for each unexcused or unplaced condition
# inherits: hd=python/honest-mutation/honest-mutation.hd::tally_gate -> feature=specs/features/honest-mutation.feature::tally_gate fails the gate for each unexcused or unplaced condition
"""tally_gate fails the gate for each unexcused or unplaced condition."""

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


def probe_tally_gate_failing_conditions():
    bad = []
    one = INVENTORY([CAND("L1")])
    caught = {0: O("caught")}
    CHECK(bad, "control, all caught", tally_gate(one, caught, O("survived"), {}, None)["gate_status"], 0)
    rows = (("undeclared survivor", one, {0: O("survived")}, {}), ("undeclared undecided", one, {0: O("undecided", "time_bound")}, {}),
            ("unplaceable", INVENTORY([CAND("L1"), CAND("L2", O("unspliced", "unknown_site"))]), caught, {}),
            ("unparsed unit", INVENTORY([CAND("L1")], ["honest-x/src/honest_x/b.py"]), caught, {}), ("record NOTHING", one, caught, None))
    for name, inventory, outcomes, declared in rows:
        CHECK(bad, name, tally_gate(inventory, outcomes, O("survived"), declared, None)["gate_status"], 1)
    return bad
