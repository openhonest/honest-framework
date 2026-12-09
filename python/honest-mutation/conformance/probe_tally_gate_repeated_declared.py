# scenario: tally_gate lets no declaration excuse a repeated identity
# inherits: hd=python/honest-mutation/honest-mutation.hd::tally_gate -> feature=specs/features/honest-mutation.feature::tally_gate lets no declaration excuse a repeated identity
"""tally_gate lets no declaration excuse a repeated identity."""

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


def probe_tally_gate_repeated_declared():
    bad = []
    got = tally_gate(INVENTORY([CAND("L1"), CAND("L2")]), {0: O("survived"), 1: O("survived")}, O("survived"), {"L1": "declared reason", "L2": "declared reason"}, None)
    CHECK(bad, "tally", got, {"total": 2, "caught": 0, "set_aside": 2, "undeclared": [], "undecided": [], "unspliced": [], "gate_status": 1})
    return bad
