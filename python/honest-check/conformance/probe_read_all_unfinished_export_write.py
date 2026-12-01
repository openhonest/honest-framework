# scenario: _read_all returns NOTHING when recovery separates an unfinished export write
# inherits: hd=python/honest-check/honest-check.hd::_read_all -> feature=specs/features/honest-check.feature::_read_all returns NOTHING when recovery separates an unfinished export write
"""Check export evidence after recovery separates an unfinished write."""

from honest_check import NOTHING, build_context
from honest_check.crossing import _read_all

_CASES = [
    ({"source": b'__all__ = ["read"]\n__all__ = [\n', "path": "exports.py", "rule_config": {}}, NOTHING),
    ({"source": b'__all__ = ["read"]\nother = [\n', "path": "exports.py", "rule_config": {}}, {"read"}),
]


def probe_read_all_unfinished_export_write():
    """Reject the unfinished export write and retain exports for unrelated damage."""
    outcomes = (
        (given["source"], _read_all(build_context(**given)), expected)
        for given, expected in _CASES
    )
    mismatches = filter(lambda outcome: outcome[1] != outcome[2], outcomes)
    return [
        f"_read_all for {source!r} returned {actual!r}, expected {expected!r}"
        for source, actual, expected in mismatches
    ]
