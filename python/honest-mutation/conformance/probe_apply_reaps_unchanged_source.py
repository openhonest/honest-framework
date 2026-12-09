# scenario: apply_reaps applies a failed cleanup to the unchanged source at position -1
# inherits: hd=python/honest-mutation/honest-mutation.hd::apply_reaps -> feature=specs/features/honest-mutation.feature::apply_reaps applies a failed cleanup to the unchanged source at position -1
"""apply_reaps applies a failed cleanup to the unchanged source at position -1."""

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


def probe_apply_reaps_unchanged_source():
    bad = []
    got = apply_reaps({-1: O("survived")}, {}, [ACT("reap", 1, JOB(-1))])
    CHECK(bad, "outcomes", got["outcomes"], {-1: O("undecided", "harness_fault")})
    CHECK(bad, "stopped", got["stopped"], None)
    return bad
