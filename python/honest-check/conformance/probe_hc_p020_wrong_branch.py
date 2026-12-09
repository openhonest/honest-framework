# scenario: _hc_p020 rejects a read on the wrong branch
# inherits: hd=python/honest-check/honest-check.hd::_hc_p020 -> feature=specs/features/honest-check.feature::_hc_p020 rejects a read on the wrong branch

CASES = {
    'not_in_branch': ('TABLE = {"a": 1, "b": 2}\ndef f(key):\n    if key not in TABLE:\n        return TABLE[key]\n    return None\n', 1),
    'member_raises': ('TABLE = {"a": 1, "b": 2}\ndef f(key):\n    if key in TABLE:\n        raise ValueError("known")\n    return TABLE[key]\n', 1),
    'true_arm_raises': ('TABLE = {"a": 1, "b": 2}\ndef f(key):\n    match key in TABLE:\n        case True:\n            raise ValueError("known")\n    return TABLE[key]\n', 1),
}


def probe_hc_p020_wrong_branch():
    from honest_check import build_context
    from honest_check.rules import _hc_p020

    bad = []
    for case, (source, expected) in CASES.items():
        found = len(_hc_p020(build_context(source.encode(), "case.py", {})))
        bad += [] if found == expected else [f"{case}: {found} findings, expected {expected}"]
    return bad
