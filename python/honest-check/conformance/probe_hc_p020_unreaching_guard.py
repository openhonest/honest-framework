# scenario: _hc_p020 rejects a guard that does not reach the read
# inherits: hd=python/honest-check/honest-check.hd::_hc_p020 -> feature=specs/features/honest-check.feature::_hc_p020 rejects a guard that does not reach the read

CASES = {
    'after_read': ('TABLE = {"a": 1, "b": 2}\ndef f(key):\n    value = TABLE[key]\n    if key not in TABLE:\n        return None\n    return value\n', 1),
    'nested_function': ('TABLE = {"a": 1, "b": 2}\ndef f(key):\n    def check():\n        if key not in TABLE:\n            raise ValueError("unknown")\n    return TABLE[key]\n', 1),
    'one_enclosing_arm': ('TABLE = {"a": 1, "b": 2}\ndef f(key, flag):\n    if flag:\n        if key not in TABLE:\n            return None\n    return TABLE[key]\n', 1),
    'discarded_test': ('TABLE = {"a": 1, "b": 2}\ndef f(key):\n    key in TABLE\n    return TABLE[key]\n', 1),
}


def probe_hc_p020_unreaching_guard():
    from honest_check import build_context
    from honest_check.rules import _hc_p020

    bad = []
    for case, (source, expected) in CASES.items():
        found = len(_hc_p020(build_context(source.encode(), "case.py", {})))
        bad += [] if found == expected else [f"{case}: {found} findings, expected {expected}"]
    return bad
