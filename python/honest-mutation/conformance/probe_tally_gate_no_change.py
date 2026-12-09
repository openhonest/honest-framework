# scenario: tally_gate counts a no_change candidate neither in total nor as unspliced
# inherits: hd=python/honest-mutation/honest-mutation.hd::tally_gate -> feature=specs/features/honest-mutation.feature::tally_gate counts a no_change candidate neither in total nor as unspliced
"""tally_gate counts a no_change candidate neither in total nor as unspliced."""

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


def probe_tally_gate_no_change():
    bad = []
    outcomes = {0: O("caught"), 1: O("caught")}
    base = tally_gate(INVENTORY([CAND("L1", 1), CAND("L2", 2)]), outcomes, O("survived"), {}, None)
    more = tally_gate(INVENTORY([CAND("L1", 1), CAND("L2", 2), CAND("L3", 3, O("unspliced", "no_change"))]), outcomes, O("survived"), {}, None)
    CHECK(bad, "base", (base["total"], base["caught"], base["unspliced"], base["gate_status"]), (2, 2, [], 0))
    CHECK(bad, "with no_change", (more["total"], more["caught"], more["unspliced"], more["gate_status"]), (2, 2, [], 0))
    return bad
