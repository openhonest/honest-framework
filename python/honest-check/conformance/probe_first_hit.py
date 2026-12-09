"""Honest probe for honest-check's _first_hit (feature Scenario: _first_hit).

_first_hit answers the value of the first row whose hit is true, in order, else the fallback; a later true row never beats an earlier one, no row true gives the fallback, and no row is evaluated for its value beyond that.
"""
def probe_first_hit():
    """_first_hit takes the first true row and otherwise the fallback."""
    try:
        from honest_check.boundary import _first_hit
    except ImportError as exc:
        return [f"cannot import _first_hit: {exc}"]
    bad = []
    for rows, fallback, expect in (
        ([(False, "a"), (True, "b"), (True, "c")], "z", "b"),
        ([(True, "a"), (True, "b")], "z", "a"),
        ([(False, "a"), (False, "b")], "z", "z"),
        ([], "z", "z"),
        ([(False, None), (True, None)], "z", None),
    ):
        got = _first_hit(rows, fallback)
        if got != expect:
            bad.append(f"_first_hit({rows!r}, {fallback!r}) -> {got!r}, expected {expect!r}")
    return bad
