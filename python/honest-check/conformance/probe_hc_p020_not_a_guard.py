# scenario: _hc_p020 rejects forms that are not guards
# inherits: hd=python/honest-check/honest-check.hd::_hc_p020 -> feature=specs/features/honest-check.feature::_hc_p020 rejects forms that are not guards

CASES = {
    'equality_is_not_membership': ('TABLE = {"a": 1, "b": 2}\ndef f(key, context=None):\n    if key == TABLE:\n        return TABLE[key]\n    return None\n', 1),
    'assert': ('TABLE = {"a": 1, "b": 2}\ndef f(key):\n    assert key in TABLE\n    return TABLE[key]\n', 1),
    'and_expression': ('TABLE = {"a": 1, "b": 2}\ndef f(key):\n    return key in TABLE and TABLE[key]\n', 1),
    'conditional_expression': ('TABLE = {"a": 1, "b": 2}\ndef f(key):\n    return TABLE[key] if key in TABLE else None\n', 1),
    'arm_condition': ('TABLE = {"a": 1, "b": 2}\ndef f(key, flag):\n    match key in TABLE:\n        case False if flag:\n            return None\n    return TABLE[key]\n', 1),
    'helper_with_lambdas': ('TABLE = {"a": 1, "b": 2}\ndef f(key, pick):\n    return pick(key in TABLE, lambda: TABLE[key], lambda: None)\n', 1),
    'compound_condition': ('TABLE = {"a": 1, "b": 2}\ndef f(key, flag):\n    if key not in TABLE and flag:\n        return None\n    return TABLE[key]\n', 1),
}


def probe_hc_p020_not_a_guard():
    from honest_check import build_context
    from honest_check.rules import _hc_p020

    bad = []
    for case, (source, expected) in CASES.items():
        found = len(_hc_p020(build_context(source.encode(), "case.py", {})))
        bad += [] if found == expected else [f"{case}: {found} findings, expected {expected}"]
    return bad
