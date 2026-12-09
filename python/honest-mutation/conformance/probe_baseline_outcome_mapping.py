# scenario: baseline_outcome maps the unchanged suite's observation
# inherits: hd=python/honest-mutation/honest-mutation-capture.hd::baseline_outcome -> feature=specs/features/honest-mutation.feature::baseline_outcome maps the unchanged suite's observation -> test=python/honest-mutation/conformance/probe_baseline_outcome_mapping.py::probe_baseline_outcome_mapping
"""baseline_outcome maps the unchanged suite's observation."""

from honest_mutation.capture import baseline_outcome

def O(observation, cause):
    return {"observation": observation, "cause": cause}

_CASES = [
    ('survived', {"outcome": O("survived", None)}, "passed"),
    ('caught', {"outcome": O("caught", None)}, "failed"),
    ('time_bound', {"outcome": O("undecided", "time_bound")}, "undecided"),
    ('memory_bound', {"outcome": O("undecided", "memory_bound")}, "undecided"),
    ('storage_bound', {"outcome": O("undecided", "storage_bound")}, "undecided"),
    ('harness_fault', {"outcome": O("undecided", "harness_fault")}, "undecided"),
]


def probe_baseline_outcome_mapping():
    bad = []
    for name, given, expect in _CASES:
        got = baseline_outcome(**given)
        if got != expect:
            bad.append(f"{name}: got {got!r}, expected {expect!r}")
    return bad
