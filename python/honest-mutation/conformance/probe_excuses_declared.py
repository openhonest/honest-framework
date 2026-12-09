# scenario: excuses accepts a declared survivor or declared time or memory bound
# inherits: hd=python/honest-mutation/honest-mutation-capture.hd::excuses -> feature=specs/features/honest-mutation.feature::excuses accepts a declared survivor or declared time or memory bound -> test=python/honest-mutation/conformance/probe_excuses_declared.py::probe_excuses_declared
"""excuses accepts a declared survivor or declared time or memory bound."""

from honest_mutation.capture import excuses

def O(observation, cause):
    return {"observation": observation, "cause": cause}

_CASES = [
    ('survived', {"outcome": O('survived', None), "declared": True}, True),
    ('time_bound', {"outcome": O('undecided', 'time_bound'), "declared": True}, True),
    ('memory_bound', {"outcome": O('undecided', 'memory_bound'), "declared": True}, True),
]


def probe_excuses_declared():
    bad = []
    for name, given, expect in _CASES:
        got = excuses(**given)
        if got != expect:
            bad.append(f"{name}: got {got!r}, expected {expect!r}")
    return bad
