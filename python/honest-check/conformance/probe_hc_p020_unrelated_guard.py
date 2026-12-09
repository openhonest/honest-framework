# scenario: _hc_p020 rejects a guard on an unrelated key or table
# inherits: hd=python/honest-check/honest-check.hd::_hc_p020 -> feature=specs/features/honest-check.feature::_hc_p020 rejects a guard on an unrelated key or table

CASES = {
    'other_key': ('TABLE = {"a": 1, "b": 2}\ndef f(key, other):\n    if other not in TABLE:\n        return None\n    return TABLE[key]\n', 1),
    'other_table': ('TABLE = {"a": 1, "b": 2}\nOTHER = {"a": 1}\ndef f(key):\n    if key not in OTHER:\n        return None\n    return TABLE[key]\n', 1),
}


def probe_hc_p020_unrelated_guard():
    from honest_check import build_context
    from honest_check.rules import _hc_p020

    bad = []
    for case, (source, expected) in CASES.items():
        found = len(_hc_p020(build_context(source.encode(), "case.py", {})))
        bad += [] if found == expected else [f"{case}: {found} findings, expected {expected}"]
    return bad
