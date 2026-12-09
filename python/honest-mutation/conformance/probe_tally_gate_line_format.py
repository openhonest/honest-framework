# scenario: tally_gate writes each listed change as its kind and label
# inherits: hd=python/honest-mutation/honest-mutation.hd::tally_gate -> feature=specs/features/honest-mutation.feature::tally_gate writes each listed change as its kind and label
"""tally_gate writes each listed change as its kind and label."""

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


def probe_tally_gate_line_format():
    bad = []
    def OF(kind, label, splice=None):
        return {**CAND(label, splice), "change_kind": kind}
    unplaced = O("unspliced", "unknown_site")
    candidates = [OF("z_kind", "S2"), OF("a_kind", "S1"), OF("c_kind", "same"), OF("d_kind", "same"), OF("y_kind", "U2", unplaced), OF("b_kind", "U1", unplaced)]
    outcomes = {0: O("survived"), 1: O("survived"), 2: O("undecided", "time_bound"), 3: O("undecided", "memory_bound")}
    got = tally_gate(INVENTORY(candidates), outcomes, O("survived"), {}, None)
    CHECK(bad, "undeclared", got["undeclared"], ["z_kind  S2", "a_kind  S1"])
    CHECK(bad, "unspliced", got["unspliced"], ["y_kind  U2", "b_kind  U1"])
    CHECK(bad, "undecided", got["undecided"], [{"position": 2, "line": "c_kind  same", "excused": False}, {"position": 3, "line": "d_kind  same", "excused": False}])
    return bad
