# scenario: _read_or indexes only a present key
# inherits: hd=python/honest-type/honest-type.hd::_read_or -> feature=specs/features/honest-type.feature::_read_or indexes only a present key
"""Check a falsey stored value and a miss that must not invoke a factory."""

from collections import defaultdict

from honest_type._util import _read_or


def probe_read_or_lookup():
    def absent_index():
        raise AssertionError("indexing an absent key called the default factory")

    table = defaultdict(absent_index, {"present": None})
    fallback = object()
    if _read_or(table, "present", fallback) is not None:
        return ["the present key lost its stored value"]
    if _read_or(table, "absent", fallback) is not fallback or set(table) != {"present"}:
        return ["the absent key did not return fallback without changing the table"]
    return []
