"""Honest probe for honest-check's _is_utf8 (feature Scenario: _is_utf8).

_is_utf8 is true for bytes that decode as UTF-8, including the empty bytes, and false for bytes that do not, and false when the text itself holds the replacement character only if it is not valid UTF-8 text.
"""
def probe_is_utf8():
    """_is_utf8 answers whether bytes are UTF-8 text."""
    try:
        from honest_check.boundary import _is_utf8
    except ImportError as exc:
        return [f"cannot import _is_utf8: {exc}"]
    bad = []
    for raw, expect in ((b"", True), (b"module demo\n", True), ("caf\u00e9".encode(), True), (b"\xff\xfe", False), (b"ok\xc3", False)):
        got = _is_utf8(raw)
        if got is not expect:
            bad.append(f"_is_utf8({raw!r}) -> {got!r}, expected {expect!r}")
    return bad
