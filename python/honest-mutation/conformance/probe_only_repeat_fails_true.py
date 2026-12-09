# scenario: only_repeat_fails is true when a repeated identity is the one failure
# inherits: hd=python/honest-mutation/honest-mutation.hd::only_repeat_fails -> feature=specs/features/honest-mutation.feature::only_repeat_fails is true when a repeated identity is the one failure
"""only_repeat_fails is true when a repeated identity is the one failure."""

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
    {"name": "every change caught", "given": _TRUE},
    {"name": "set-aside survivor and excused undecided",
     "given": {**_TRUE, "tally": {**_TALLY, "caught": 0, "set_aside": 1, "undecided": [{"position": 1, "line": "number_shift  u", "excused": True}]}}},
]


def probe_only_repeat_fails_true():
    bad = []
    for case in _CASES:
        check(bad, case["name"], only_repeat_fails(**case["given"]), True)
    return bad
