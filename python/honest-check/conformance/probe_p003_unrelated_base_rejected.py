# scenario: _hc_p003 rejects an unrelated base although BaseException is approved
# inherits: hd=python/honest-check/honest-check.hd::_hc_p003 -> feature=specs/features/honest-check.feature::_hc_p003 rejects an unrelated base although BaseException is approved


def probe_p003_unrelated_base_rejected():
    import re
    from honest_check import build_context
    from honest_check.rules import _hc_p003

    source = (
        b"class Kind(Enum): pass\n"
        b"class Mixed(BaseException, Enum): pass\n"
        b"class Stop(KeyboardInterrupt): pass\n"
        b"class Foreign(Error): pass\n"
    )
    actual = [
        (finding["rule_id"], finding["source_location"], re.findall(r"'(\w+)'", finding["message"]))
        for finding in _hc_p003(build_context(source, "case.py", {}))
    ]
    expected = [("HC-P003", f"case.py:{line}:1", [name]) for line, name in ((1, "Enum"), (2, "Enum"), (3, "KeyboardInterrupt"), (4, "Error"))]
    return [] if actual == expected else [f"unrelated bases -> {actual!r}, expected {expected!r}"]
