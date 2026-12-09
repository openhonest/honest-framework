# scenario: _hc_p020 exempts only the proved read in a function
# inherits: hd=python/honest-check/honest-check.hd::_hc_p020 -> feature=specs/features/honest-check.feature::_hc_p020 exempts only the proved read in a function

CASES = {
    'second_read_only': ('TABLE = {"a": 1, "b": 2}\ndef f(first, second):\n    if first not in TABLE:\n        return None\n    kept = TABLE[first]\n    return kept, TABLE[second]\n', 1),
}


def probe_hc_p020_one_read_only():
    from honest_check import build_context
    from honest_check.rules import _hc_p020

    bad = []
    for case, (source, expected) in CASES.items():
        found = len(_hc_p020(build_context(source.encode(), "case.py", {})))
        bad += [] if found == expected else [f"{case}: {found} findings, expected {expected}"]
    found = _hc_p020(build_context(CASES["second_read_only"][0].encode(), "case.py", {}))
    bad += [] if [f["source_location"].split(":")[1] for f in found] == ["6"] else [f"second_read_only: findings {[f['source_location'] for f in found]}, expected line 6"]
    return bad
