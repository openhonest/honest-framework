# scenario: apply_reaps stops the run for a failed cleanup with no judged change
# inherits: hd=python/honest-mutation/honest-mutation.hd::apply_reaps -> feature=specs/features/honest-mutation.feature::apply_reaps stops the run for a failed cleanup with no judged change
"""apply_reaps stops the run for a failed cleanup with no judged change."""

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


def probe_apply_reaps_unjudged_stops():
    bad = []
    got = apply_reaps({3: O("caught"), 5: O("survived")}, {3: "kept text"}, [ACT("reap", 1)])
    CHECK(bad, "result", got, {"outcomes": {3: O("caught"), 5: O("survived")}, "reasons": {3: "kept text"}, "stopped": "harness_fault"})
    return bad
