# scenario: splice_outcome returns NOTHING for a change that can run
# inherits: hd=python/honest-mutation/honest-mutation-capture.hd::splice_outcome -> feature=specs/features/honest-mutation.feature::splice_outcome returns NOTHING for a change that can run -> test=python/honest-mutation/conformance/probe_splice_outcome_runnable.py::probe_splice_outcome_runnable
"""splice_outcome returns NOTHING for a change that can run."""

from honest_mutation.capture import splice_outcome

_CASES = [
    ('runnable change', {'equal_text': False, 'location_known': True, 'text_matched': True}, None),
]


def probe_splice_outcome_runnable():
    bad = []
    for name, given, expect in _CASES:
        got = splice_outcome(**given)
        if got != expect:
            bad.append(f"{name}: got {got!r}, expected {expect!r}")
    return bad
