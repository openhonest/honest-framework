# scenario: tally_gate fails a repeated located identity although every change was caught
# inherits: hd=python/honest-mutation/honest-mutation.hd::tally_gate -> feature=specs/features/honest-mutation.feature::tally_gate fails a repeated located identity although every change was caught
"""tally_gate fails a repeated located identity although every change was caught."""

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


def probe_tally_gate_repeated_caught():
    bad = []
    outcomes = {0: O("caught"), 1: O("caught")}
    got = tally_gate(INVENTORY([CAND("L1"), CAND("L2")]), outcomes, O("survived"), {}, None)
    CHECK(bad, "tally", got, {"total": 2, "caught": 2, "set_aside": 0, "undeclared": [], "undecided": [], "unspliced": [], "gate_status": 1})
    CHECK(bad, "outcomes unchanged", outcomes, {0: O("caught"), 1: O("caught")})
    return bad
