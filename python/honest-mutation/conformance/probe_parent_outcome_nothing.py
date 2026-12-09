# scenario: parent_outcome returns NOTHING for a waiting result or a healthy busy worker
# inherits: hd=python/honest-mutation/honest-mutation-capture.hd::parent_outcome -> feature=specs/features/honest-mutation.feature::parent_outcome returns NOTHING for a waiting result or a healthy busy worker -> test=python/honest-mutation/conformance/probe_parent_outcome_nothing.py::probe_parent_outcome_nothing
"""parent_outcome returns NOTHING for a waiting result or a healthy busy worker."""

from honest_mutation.capture import parent_outcome

_CASES = [
    ('result waiting, alive=True over=False past=False', {'has_result': True, 'alive': True, 'channel_failed': False, 'over_memory': False, 'past_deadline': False}, None),
    ('result waiting, alive=True over=False past=True', {'has_result': True, 'alive': True, 'channel_failed': False, 'over_memory': False, 'past_deadline': True}, None),
    ('result waiting, alive=True over=True past=False', {'has_result': True, 'alive': True, 'channel_failed': False, 'over_memory': True, 'past_deadline': False}, None),
    ('result waiting, alive=True over=True past=True', {'has_result': True, 'alive': True, 'channel_failed': False, 'over_memory': True, 'past_deadline': True}, None),
    ('result waiting, alive=False over=False past=False', {'has_result': True, 'alive': False, 'channel_failed': False, 'over_memory': False, 'past_deadline': False}, None),
    ('result waiting, alive=False over=False past=True', {'has_result': True, 'alive': False, 'channel_failed': False, 'over_memory': False, 'past_deadline': True}, None),
    ('result waiting, alive=False over=True past=False', {'has_result': True, 'alive': False, 'channel_failed': False, 'over_memory': True, 'past_deadline': False}, None),
    ('result waiting, alive=False over=True past=True', {'has_result': True, 'alive': False, 'channel_failed': False, 'over_memory': True, 'past_deadline': True}, None),
    ('healthy busy worker', {'has_result': False, 'alive': True, 'channel_failed': False, 'over_memory': False, 'past_deadline': False}, None),
]


def probe_parent_outcome_nothing():
    bad = []
    for name, given, expect in _CASES:
        got = parent_outcome(**given)
        if got != expect:
            bad.append(f"{name}: got {got!r}, expected {expect!r}")
    return bad
