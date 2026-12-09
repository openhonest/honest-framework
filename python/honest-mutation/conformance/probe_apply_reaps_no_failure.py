# scenario: apply_reaps changes nothing when no cleanup failed
# inherits: hd=python/honest-mutation/honest-mutation.hd::apply_reaps -> feature=specs/features/honest-mutation.feature::apply_reaps changes nothing when no cleanup failed
"""apply_reaps changes nothing when no cleanup failed."""

from honest_mutation.run import apply_reaps


def O(observation, cause=None):
    return {"observation": observation, "cause": cause}


def CHECK(bad, name, got, expect):
    if got != expect:
        bad.append(f"{name}: got {got!r}, expected {expect!r}")


def probe_apply_reaps_no_failure():
    bad = []
    got = apply_reaps({3: O("caught")}, {3: "kept text"}, [])
    CHECK(bad, "result", got, {"outcomes": {3: O("caught")}, "reasons": {3: "kept text"}, "stopped": None})
    return bad
