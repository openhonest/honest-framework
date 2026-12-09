# scenario: splice_outcome names the first reason a change cannot be placed
# inherits: hd=python/honest-mutation/honest-mutation-capture.hd::splice_outcome -> feature=specs/features/honest-mutation.feature::splice_outcome names the first reason a change cannot be placed -> test=python/honest-mutation/conformance/probe_splice_outcome_first_reason.py::probe_splice_outcome_first_reason
"""splice_outcome names the first reason a change cannot be placed."""

from honest_mutation.capture import splice_outcome

def O(observation, cause):
    return {"observation": observation, "cause": cause}

_CASES = [
    ('equal text beats the rest', {'equal_text': True, 'location_known': False, 'text_matched': False}, O("unspliced", "no_change")),
    ('equal text with known location', {'equal_text': True, 'location_known': True, 'text_matched': False}, O("unspliced", "no_change")),
    ('equal text unknown but matched', {'equal_text': True, 'location_known': False, 'text_matched': True}, O("unspliced", "no_change")),
    ('explicit no change on a placeable site', {'equal_text': True, 'location_known': True, 'text_matched': True}, O("unspliced", "no_change")),
    ('unknown location', {'equal_text': False, 'location_known': False, 'text_matched': False}, O("unspliced", "unknown_site")),
    ('unknown location beats matched text', {'equal_text': False, 'location_known': False, 'text_matched': True}, O("unspliced", "unknown_site")),
    ('unmatched text', {'equal_text': False, 'location_known': True, 'text_matched': False}, O("unspliced", "original_mismatch")),
]


def probe_splice_outcome_first_reason():
    bad = []
    for name, given, expect in _CASES:
        got = splice_outcome(**given)
        if got != expect:
            bad.append(f"{name}: got {got!r}, expected {expect!r}")
    return bad
