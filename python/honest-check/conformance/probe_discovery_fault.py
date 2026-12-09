"""Honest probe for honest-check's _discovery_fault (feature Scenario: _discovery_fault).

_discovery_fault builds honest-check's {problem, remedy} Fault for a file whose declaration could not be chosen: the problem names the file and the reason, the remedy tells the author to give the file one owning declaration that parses.
"""
def probe_discovery_fault():
    """_discovery_fault names the file and the reason, and carries a remedy."""
    try:
        from honest_check.orchestrate import _discovery_fault
    except ImportError as exc:
        return [f"cannot import _discovery_fault: {exc}"]
    got = _discovery_fault("python/honest-demo/src/a.py", "two declarations own it")
    bad = []
    if sorted(got) != ["problem", "remedy"]:
        bad.append(f"_discovery_fault keys -> {sorted(got)!r}, expected problem and remedy")
        return bad
    if "python/honest-demo/src/a.py" not in got["problem"] or "two declarations own it" not in got["problem"]:
        bad.append(f"_discovery_fault problem -> {got['problem']!r}, expected the file and the reason")
    if "owning declaration" not in got["remedy"]:
        bad.append(f"_discovery_fault remedy -> {got['remedy']!r}, expected advice naming one owning declaration")
    return bad
