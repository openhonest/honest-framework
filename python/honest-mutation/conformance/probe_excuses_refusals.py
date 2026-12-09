# scenario: excuses refuses infrastructure faults and everything undeclared
# inherits: hd=python/honest-mutation/honest-mutation-capture.hd::excuses -> feature=specs/features/honest-mutation.feature::excuses refuses infrastructure faults and everything undeclared -> test=python/honest-mutation/conformance/probe_excuses_refusals.py::probe_excuses_refusals
"""excuses refuses infrastructure faults and everything undeclared."""

from honest_mutation.capture import excuses

def O(observation, cause):
    return {"observation": observation, "cause": cause}

_CASES = [
    ('declared storage_bound', {"outcome": O('undecided', 'storage_bound'), "declared": True}, False),
    ('declared harness_fault', {"outcome": O('undecided', 'harness_fault'), "declared": True}, False),
    ('declared caught', {"outcome": O('caught', None), "declared": True}, False),
    ('declared no_change', {"outcome": O('unspliced', 'no_change'), "declared": True}, False),
    ('declared not_run', {"outcome": O('not_run', None), "declared": True}, False),
    ('undeclared survived', {"outcome": O('survived', None), "declared": False}, False),
    ('undeclared time_bound', {"outcome": O('undecided', 'time_bound'), "declared": False}, False),
    ('undeclared memory_bound', {"outcome": O('undecided', 'memory_bound'), "declared": False}, False),
    ('undeclared storage_bound', {"outcome": O('undecided', 'storage_bound'), "declared": False}, False),
    ('undeclared harness_fault', {"outcome": O('undecided', 'harness_fault'), "declared": False}, False),
    ('undeclared caught', {"outcome": O('caught', None), "declared": False}, False),
]


def probe_excuses_refusals():
    bad = []
    for name, given, expect in _CASES:
        got = excuses(**given)
        if got != expect:
            bad.append(f"{name}: got {got!r}, expected {expect!r}")
    return bad
