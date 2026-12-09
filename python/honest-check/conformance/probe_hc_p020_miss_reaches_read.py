# scenario: _hc_p020 rejects a miss that reaches the read
# inherits: hd=python/honest-check/honest-check.hd::_hc_p020 -> feature=specs/features/honest-check.feature::_hc_p020 rejects a miss that reaches the read

CASES = {
    'body_only_assigns': ('TABLE = {"a": 1, "b": 2}\ndef f(key):\n    if key not in TABLE:\n        seen = False\n    return TABLE[key]\n', 1),
    'arm_only_calls': ('TABLE = {"a": 1, "b": 2}\ndef f(key, note):\n    match key in TABLE:\n        case False:\n            note(key)\n    return TABLE[key]\n', 1),
    'raise_swallowed': ('TABLE = {"a": 1, "b": 2}\ndef f(key):\n    try:\n        if key not in TABLE:\n            raise ValueError("unknown")\n    except ValueError:\n        pass\n    return TABLE[key]\n', 1),
}


def probe_hc_p020_miss_reaches_read():
    from honest_check import build_context
    from honest_check.rules import _hc_p020

    bad = []
    for case, (source, expected) in CASES.items():
        found = len(_hc_p020(build_context(source.encode(), "case.py", {})))
        bad += [] if found == expected else [f"{case}: {found} findings, expected {expected}"]
    return bad
