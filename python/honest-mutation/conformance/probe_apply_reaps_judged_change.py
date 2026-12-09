# scenario: apply_reaps turns a judged change whose cleanup failed into a harness fault
# inherits: hd=python/honest-mutation/honest-mutation.hd::apply_reaps -> feature=specs/features/honest-mutation.feature::apply_reaps turns a judged change whose cleanup failed into a harness fault
"""apply_reaps turns a judged change whose cleanup failed into a harness fault."""

from honest_mutation.run import apply_reaps


def O(observation, cause=None):
    return {"observation": observation, "cause": cause}


def CHECK(bad, name, got, expect):
    if got != expect:
        bad.append(f"{name}: got {got!r}, expected {expect!r}")


def JOB(position):
    return {"position": position, "fqmn": "honest_x.a", "path": "honest-x/src/honest_x/a.py", "source": f"x = {position}\n"}


def ACT(kind, worker, job=None):
    return {"kind": kind, "worker": worker, "job": job}


def probe_apply_reaps_judged_change():
    bad = []
    outcomes = {3: O("undecided", "time_bound"), 5: O("caught")}
    reasons = {3: "did not finish", 5: "kept text"}
    got = apply_reaps(outcomes, reasons, [ACT("reap", 1, JOB(3))])
    CHECK(bad, "outcomes", got["outcomes"], {3: O("undecided", "harness_fault"), 5: O("caught")})
    said = got["reasons"].get(3, "").lower()
    CHECK(bad, "exact reason", said, "the worker cleanup failed")
    CHECK(bad, "other reason", got["reasons"].get(5), "kept text")
    CHECK(bad, "stopped", got["stopped"], None)
    return bad
