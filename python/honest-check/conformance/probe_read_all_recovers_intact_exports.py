# scenario: _read_all returns an intact export list despite unrelated syntax damage
# inherits: hd=python/honest-check/honest-check.hd::_read_all -> feature=specs/features/honest-check.feature::_read_all returns an intact export list despite unrelated syntax damage
"""Check that unrelated syntax damage preserves intact literal exports."""

from honest_check import build_context
from honest_check.crossing import _read_all

_CASES = [
    (b'# caf\xc3\xa9\r\n__all__ = ["read", "write", "read"]\r\nbroken =\r', {"read", "write"}),
]


def probe_read_all_recovers_intact_exports():
    """Return failures for intact exports retained by parser recovery."""
    failures = []
    for raw, expected in _CASES:
        source = raw.replace(b"\r\n", b"\n").replace(b"\r", b"\n")
        export_context = build_context(source, "exports.py", {})
        actual = _read_all(export_context)
        if actual != expected:
            failures.append(f"_read_all recovered exports: got {actual!r}, expected {sorted(expected)!r}")
    return failures
