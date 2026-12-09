# scenario: read_law accepts only one identifier
# inherits: hd=python/honest-mutation/honest-mutation.hd::read_law -> feature=specs/features/honest-mutation.feature::read_law accepts only one identifier -> test=python/honest-mutation/conformance/probe_read_law_accepts_only_one_identifier.py::probe_read_law_accepts_only_one_identifier
"""read_law accepts only one identifier."""

import pathlib
import tempfile

import honest_mutation.run as unit


def check(bad, label, got, expect):
    if got != expect:
        bad.append(f"{label}: got {got!r}, expected {expect!r}")

CASES = {
    "128 characters": (b"a" * 128, "a" * 128), "129 characters": (b"a" * 129, None), "one identifier": (b"law_a_1", "law_a_1"), "two lines": (b"law_a\nlaw_b", None),
    "trailing newline": (b"law_a\n", None), "upper case": (b"LAW_A", None), "exception text": (b"Traceback (most recent call last):", None), "empty": (b"", None), "a space": (b"law a", None),
}


def probe_read_law_accepts_only_one_identifier():
    bad = []
    for label, (data, expect) in CASES.items():
        with tempfile.TemporaryDirectory() as tmp:
            pathlib.Path(tmp, "law").write_bytes(data)
            check(bad, label, unit.read_law(tmp), expect)
    with tempfile.TemporaryDirectory() as tmp:
        check(bad, "no file", unit.read_law(tmp), None)
        pathlib.Path(tmp, "law").mkdir()
        check(bad, "a directory in its place", unit.read_law(tmp), None)
    return bad
