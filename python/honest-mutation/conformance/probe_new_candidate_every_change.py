# scenario: new_candidate records every generated change including one that cannot run
# inherits: hd=python/honest-mutation/honest-mutation-capture.hd::new_candidate -> feature=specs/features/honest-mutation.feature::new_candidate records every generated change including one that cannot run -> test=python/honest-mutation/conformance/probe_new_candidate_every_change.py::probe_new_candidate_every_change
"""new_candidate records every generated change including one that cannot run."""

from honest_mutation.capture import new_candidate

def C(**changed):
    return {"unit": "honest-x/src/honest_x/a.py", "change_kind": "kind_a", "location": "loc-a", "original": "aa", "replacement": "bb", "label": "label-a", "span": {"start_byte": 3, "end_byte": 5}, "splice": None, **changed}


def E(observation, cause, **changed):
    candidate = C(**changed)
    return {**{key: value for key, value in candidate.items() if key != "splice"}, "observation": observation, "cause": cause}

_CASES = [
    ('unlocated and unplaceable', C(location=None, original=None, replacement=None, span=None, splice={"observation": "unspliced", "cause": "unknown_site"}), C(location=None, original=None, replacement=None, span=None, splice={"observation": "unspliced", "cause": "unknown_site"})),
    ('located and runnable', C(), C()),
    ('empty text stays empty', C(original="", replacement=""), C(original="", replacement="")),
]


def probe_new_candidate_every_change():
    bad = []
    for name, given, expect in _CASES:
        got = new_candidate(**given)
        if got != expect:
            bad.append(f"{name}: got {got!r}, expected {expect!r}")
    return bad
