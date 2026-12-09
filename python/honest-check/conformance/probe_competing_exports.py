# scenario: _read_all returns NOTHING when recovery retains competing export evidence
# inherits: hd=python/honest-check/honest-check.hd::_read_all -> feature=specs/features/honest-check.feature::_read_all returns NOTHING when recovery retains competing export evidence
"""Check competing and intact export evidence in recovered Python roots."""

from honest_check import NOTHING, build_context
from honest_check.crossing import _read_all

_CASES = (
    (
        "competing exports",
        b'# caf\xc3\xa9\n__all__ = ["read"]\n__all__ = ["write"]\nbroken =\n',
        NOTHING,
        "None",
    ),
    (
        "intact control",
        b'# caf\xc3\xa9\n__all__ = ["read", "write", "read"]\nbroken =\n',
        {"read", "write"},
        "['read', 'write']",
    ),
)


def probe_competing_exports():
    """Return failures for the ambiguous export list and the intact control."""
    outcomes = [
        (label, _read_all(build_context(source, "exports.py", {})), expected, description)
        for label, source, expected, description in _CASES
    ]
    mismatches = filter(lambda outcome: outcome[1] != outcome[2], outcomes)
    return [
        f"_read_all {label}: got {actual!r}, expected {description}"
        for label, actual, _, description in mismatches
    ]
