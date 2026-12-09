# scenario: parent_outcome reports memory before the deadline for a live worker
# inherits: hd=python/honest-mutation/honest-mutation-capture.hd::parent_outcome -> feature=specs/features/honest-mutation.feature::parent_outcome reports memory before the deadline for a live worker -> test=python/honest-mutation/conformance/probe_parent_outcome_memory_then_deadline.py::probe_parent_outcome_memory_then_deadline
"""parent_outcome reports memory before the deadline for a live worker."""

from honest_mutation.capture import parent_outcome

def O(observation, cause):
    return {"observation": observation, "cause": cause}

_CASES = [
    ('over memory and past deadline', {'has_result': False, 'alive': True, 'channel_failed': False, 'over_memory': True, 'past_deadline': True}, O("undecided", "memory_bound")),
    ('over memory only', {'has_result': False, 'alive': True, 'channel_failed': False, 'over_memory': True, 'past_deadline': False}, O("undecided", "memory_bound")),
    ('past deadline only', {'has_result': False, 'alive': True, 'channel_failed': False, 'over_memory': False, 'past_deadline': True}, O("undecided", "time_bound")),
]


def probe_parent_outcome_memory_then_deadline():
    bad = []
    for name, given, expect in _CASES:
        got = parent_outcome(**given)
        if got != expect:
            bad.append(f"{name}: got {got!r}, expected {expect!r}")
    return bad
