"""Honest probe for honest-check's read_ownership (feature Scenario: read_ownership).

read_ownership reads the first line only: no claim unless it starts '# Ownership:', one file for a single repository path, and malformed for no path, a second path, a wildcard, a directory or a path with no extension.
"""
def probe_read_ownership():
    """read_ownership classifies the first line."""
    try:
        from honest_check.boundary import read_ownership
    except ImportError as exc:
        return [f"cannot import read_ownership: {exc}"]
    bad = []
    path = "python/honest-demo/src/honest_demo/a.py"
    prefix = "# Ownership: this declaration owns "
    pattern_reason = "it names more than one file or a pattern"
    empty_reason = "it names no file after 'owns'"
    cases = (
        ("module demo\n", "none", "", ""),
        ("# a comment\n" + prefix + path + ".\n", "none", "", ""),
        (prefix + path + ". It owns no other file.\n", "file", path, ""),
        (prefix + path + ", and reads __init__.py.", "malformed", path + ",", f"{path + ','!r} is not one source file"),
        (prefix.rstrip(), "malformed", "", empty_reason),
        ("# Ownership: something else", "malformed", "", empty_reason),
        (prefix + path + " and python/x/b.py.", "malformed", path, pattern_reason),
        (prefix + "python/honest-demo/src/*.py.", "malformed", "python/honest-demo/src/*.py", pattern_reason),
        (prefix + "python/honest-demo/src/?.py.", "malformed", "python/honest-demo/src/?.py", pattern_reason),
        (prefix + path + " and *.py.", "malformed", path, pattern_reason),
        (prefix + "python/honest-demo/src/.", "malformed", "python/honest-demo/src/", "'python/honest-demo/src/' is not one source file"),
        (prefix + "a.py.", "malformed", "a.py", "'a.py' is not one source file"),
    )
    for text, kind, owned, reason in cases:
        got = read_ownership(text)
        expected = {"kind": kind, "path": owned, "reason": reason}
        if got != expected:
            bad.append(f"read_ownership({text!r}) -> {got!r}, expected {expected!r}")
    return bad
