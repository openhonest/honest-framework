# scenario: _hc_p020 accepts a read inside the member branch whatever the miss returns
# inherits: hd=python/honest-check/honest-check.hd::_hc_p020 -> feature=specs/features/honest-check.feature::_hc_p020 accepts a read inside the member branch whatever the miss returns

CASES = {
    'member_branch': ('TABLE = {"a": 1, "b": 2}\ndef f(key):\n    if key in TABLE:\n        return TABLE[key]\n    return {"tag": "NoMatch"}\n', 0),
}


def probe_hc_p020_member_branch():
    from honest_check import build_context
    from honest_check.rules import _hc_p020

    bad = []
    for case, (source, expected) in CASES.items():
        found = len(_hc_p020(build_context(source.encode(), "case.py", {})))
        bad += [] if found == expected else [f"{case}: {found} findings, expected {expected}"]
    return bad
