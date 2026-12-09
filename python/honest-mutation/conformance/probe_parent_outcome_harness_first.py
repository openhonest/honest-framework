# scenario: parent_outcome reports a dead worker or failed channel as harness_fault before any bound
# inherits: hd=python/honest-mutation/honest-mutation-capture.hd::parent_outcome -> feature=specs/features/honest-mutation.feature::parent_outcome reports a dead worker or failed channel as harness_fault before any bound -> test=python/honest-mutation/conformance/probe_parent_outcome_harness_first.py::probe_parent_outcome_harness_first
"""parent_outcome reports a dead worker or failed channel as harness_fault before any bound."""

from honest_mutation.capture import parent_outcome

def O(observation, cause):
    return {"observation": observation, "cause": cause}

_CASES = [
    ('dead worker, channel_failed=False over=False past=False', {'has_result': False, 'alive': False, 'channel_failed': False, 'over_memory': False, 'past_deadline': False}, O("undecided", "harness_fault")),
    ('dead worker, channel_failed=False over=False past=True', {'has_result': False, 'alive': False, 'channel_failed': False, 'over_memory': False, 'past_deadline': True}, O("undecided", "harness_fault")),
    ('dead worker, channel_failed=False over=True past=False', {'has_result': False, 'alive': False, 'channel_failed': False, 'over_memory': True, 'past_deadline': False}, O("undecided", "harness_fault")),
    ('dead worker, channel_failed=False over=True past=True', {'has_result': False, 'alive': False, 'channel_failed': False, 'over_memory': True, 'past_deadline': True}, O("undecided", "harness_fault")),
    ('dead worker, channel_failed=True over=False past=False', {'has_result': False, 'alive': False, 'channel_failed': True, 'over_memory': False, 'past_deadline': False}, O("undecided", "harness_fault")),
    ('dead worker, channel_failed=True over=False past=True', {'has_result': False, 'alive': False, 'channel_failed': True, 'over_memory': False, 'past_deadline': True}, O("undecided", "harness_fault")),
    ('dead worker, channel_failed=True over=True past=False', {'has_result': False, 'alive': False, 'channel_failed': True, 'over_memory': True, 'past_deadline': False}, O("undecided", "harness_fault")),
    ('dead worker, channel_failed=True over=True past=True', {'has_result': False, 'alive': False, 'channel_failed': True, 'over_memory': True, 'past_deadline': True}, O("undecided", "harness_fault")),
    ('failed channel, live, inside bounds, has_result=False', {'has_result': False, 'alive': True, 'channel_failed': True, 'over_memory': False, 'past_deadline': False}, O("undecided", "harness_fault")),
    ('failed channel, live, inside bounds, has_result=True', {'has_result': True, 'alive': True, 'channel_failed': True, 'over_memory': False, 'past_deadline': False}, O("undecided", "harness_fault")),
    ('failed channel, live, has_result=False over=True past=False', {'has_result': False, 'alive': True, 'channel_failed': True, 'over_memory': True, 'past_deadline': False}, O("undecided", "harness_fault")),
    ('failed channel, live, has_result=False over=False past=True', {'has_result': False, 'alive': True, 'channel_failed': True, 'over_memory': False, 'past_deadline': True}, O("undecided", "harness_fault")),
    ('failed channel, live, has_result=False over=True past=True', {'has_result': False, 'alive': True, 'channel_failed': True, 'over_memory': True, 'past_deadline': True}, O("undecided", "harness_fault")),
    ('failed channel, live, has_result=True over=True past=False', {'has_result': True, 'alive': True, 'channel_failed': True, 'over_memory': True, 'past_deadline': False}, O("undecided", "harness_fault")),
    ('failed channel, live, has_result=True over=False past=True', {'has_result': True, 'alive': True, 'channel_failed': True, 'over_memory': False, 'past_deadline': True}, O("undecided", "harness_fault")),
    ('failed channel, live, has_result=True over=True past=True', {'has_result': True, 'alive': True, 'channel_failed': True, 'over_memory': True, 'past_deadline': True}, O("undecided", "harness_fault")),
    ('waiting result on a failed channel, dead worker', {'has_result': True, 'alive': False, 'channel_failed': True, 'over_memory': False, 'past_deadline': False}, O("undecided", "harness_fault")),
]


def probe_parent_outcome_harness_first():
    bad = []
    for name, given, expect in _CASES:
        got = parent_outcome(**given)
        if got != expect:
            bad.append(f"{name}: got {got!r}, expected {expect!r}")
    return bad
