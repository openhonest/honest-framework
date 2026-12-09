# scenario: _hc_p020 accepts a declared miss outcome that names neither the key nor the table
# inherits: hd=python/honest-check/honest-check.hd::_hc_p020 -> feature=specs/features/honest-check.feature::_hc_p020 accepts a declared miss outcome that names neither the key nor the table

CASES = {
    'match_no_match': ('TABLE = {"a": 1, "b": 2}\ndef f(key):\n    match key in TABLE:\n        case False:\n            return {"tag": "NoMatch"}\n        case True:\n            return TABLE[key]\n', 0),
    'returns_none': ('TABLE = {"a": 1, "b": 2}\ndef f(key):\n    if key not in TABLE:\n        return None\n    return TABLE[key]\n', 0),
    'other_arm': ('TABLE = {"a": 1, "b": 2}\ndef f(key):\n    if key in TABLE:\n        value = TABLE[key]\n    else:\n        return 0\n    return value\n', 0),
}


def probe_hc_p020_declared_miss():
    from honest_check import build_context
    from honest_check.rules import _hc_p020

    bad = []
    for case, (source, expected) in CASES.items():
        found = len(_hc_p020(build_context(source.encode(), "case.py", {})))
        bad += [] if found == expected else [f"{case}: {found} findings, expected {expected}"]
    return bad
