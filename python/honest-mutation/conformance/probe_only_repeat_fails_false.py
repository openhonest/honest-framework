# scenario: only_repeat_fails is false when anything else fails the gate
# inherits: hd=python/honest-mutation/honest-mutation.hd::only_repeat_fails -> feature=specs/features/honest-mutation.feature::only_repeat_fails is false when anything else fails the gate
"""only_repeat_fails is false when anything else fails the gate."""

def check(bad, label, got, expect):
    if got != expect:
        bad.append(f"{label}: got {got!r}, expected {expect!r}")


from honest_mutation.run import only_repeat_fails

_CHANGE = {"unit": "u.py", "change_kind": "number_shift", "location": "1:0", "original": "1", "replacement": "2",
           "label": "u.py:1 1->2", "span": {"start_byte": 4, "end_byte": 5}, "splice": None}
_REPEAT = {"candidates": [_CHANGE, _CHANGE], "jobs": [], "unparsed": []}
_SURVIVED = {"observation": "survived", "cause": None}
_TALLY = {"total": 2, "caught": 2, "set_aside": 0, "undeclared": [], "undecided": [], "unspliced": [], "gate_status": 1}
_TRUE = {"inventory": _REPEAT, "tally": _TALLY, "baseline": _SURVIVED, "record_readable": True, "stopped": None}

_CASES = [
    {"name": "no repeat", "change": {"inventory": {**_REPEAT, "candidates": [_CHANGE]}}},
    {"name": "caught baseline", "change": {"baseline": {"observation": "caught", "cause": None}}},
    {"name": "undecided baseline", "change": {"baseline": {"observation": "undecided", "cause": "time_bound"}}},
    {"name": "record unreadable", "change": {"record_readable": False}},
    {"name": "stopped", "change": {"stopped": "harness_fault"}},
    {"name": "unparsed unit", "change": {"inventory": {**_REPEAT, "unparsed": ["v.py"]}}},
    {"name": "undeclared entry", "change": {"tally": {**_TALLY, "caught": 1, "undeclared": ["number_shift  u"]}}},
    {"name": "unspliced entry", "change": {"tally": {**_TALLY, "unspliced": ["number_shift  u"]}}},
    {"name": "unexcused undecided", "change": {"tally": {**_TALLY, "caught": 1, "undecided": [{"position": 1, "line": "number_shift  u", "excused": False}]}}},
    {"name": "a change without an outcome", "change": {"tally": {**_TALLY, "total": 3}}},
]


def probe_only_repeat_fails_false():
    bad = []
    for case in _CASES:
        check(bad, case["name"], only_repeat_fails(**{**_TRUE, **case["change"]}), False)
    return bad
