# scenario: apply_reaps handles a judged and an unjudged failed cleanup together
# inherits: hd=python/honest-mutation/honest-mutation.hd::apply_reaps -> feature=specs/features/honest-mutation.feature::apply_reaps handles a judged and an unjudged failed cleanup together
"""apply_reaps handles a judged and an unjudged failed cleanup together."""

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


def probe_apply_reaps_both_kinds():
    bad = []
    for name, failed in (("judged first", [ACT("reap", 1, JOB(3)), ACT("reap", 2)]), ("unjudged first", [ACT("reap", 2), ACT("reap", 1, JOB(3))])):
        got = apply_reaps({3: O("caught")}, {}, failed)
        CHECK(bad, name, (got["outcomes"], got["stopped"]), ({3: O("undecided", "harness_fault")}, "harness_fault"))
    return bad
