# scenario: tally_gate fails a baseline that did not survive even with no candidates
# inherits: hd=python/honest-mutation/honest-mutation.hd::tally_gate -> feature=specs/features/honest-mutation.feature::tally_gate fails a baseline that did not survive even with no candidates
"""tally_gate fails a baseline that did not survive even with no candidates."""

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


def probe_tally_gate_failed_baseline():
    bad = []
    for name, baseline in (("caught", O("caught")), ("undecided", O("undecided", "time_bound"))):
        CHECK(bad, name, tally_gate(INVENTORY([]), {}, baseline, {"L1": "declared reason"}, None)["gate_status"], 1)
    CHECK(bad, "control, survived", tally_gate(INVENTORY([]), {}, O("survived"), {}, None)["gate_status"], 0)
    return bad
