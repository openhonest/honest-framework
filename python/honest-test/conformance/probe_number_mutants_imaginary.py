# scenario: _number_mutants skips imaginary tokens and preserves integer order
# inherits: hd=python/honest-test/honest-test.hd::_number_mutants -> feature=specs/features/honest-test.feature::_number_mutants skips imaginary tokens and preserves integer order
from tree_sitter import Point

from honest_test import parse_source
from honest_test.analyze import _number_mutants, read_numeric_inventory

_SOURCE = '7\n2j\n3J\n9\n'
_EXPECTED = [
    {
        "span": {"start_byte": 0, "end_byte": 1},
        "location": f"{Point(0, 0)}-{Point(0, 1)}",
        "change_kind": "number_shift",
        "original": '7',
        "replacement": '6',
    },
    {
        "span": {"start_byte": 0, "end_byte": 1},
        "location": f"{Point(0, 0)}-{Point(0, 1)}",
        "change_kind": "number_shift",
        "original": '7',
        "replacement": '8',
    },
    {
        "span": {"start_byte": 8, "end_byte": 9},
        "location": f"{Point(3, 0)}-{Point(3, 1)}",
        "change_kind": "number_shift",
        "original": '9',
        "replacement": '8',
    },
    {
        "span": {"start_byte": 8, "end_byte": 9},
        "location": f"{Point(3, 0)}-{Point(3, 1)}",
        "change_kind": "number_shift",
        "original": '9',
        "replacement": '10',
    },
]


def run() -> list[str]:
    root = parse_source(_SOURCE)
    actual = _number_mutants(root, read_numeric_inventory(root))
    if actual != _EXPECTED:
        return [f"expected {_EXPECTED!r}, got {actual!r}"]
    return []
