# scenario: _number_mutants shifts hexadecimal octal and binary tokens
# inherits: hd=python/honest-test/honest-test.hd::_number_mutants -> feature=specs/features/honest-test.feature::_number_mutants shifts hexadecimal octal and binary tokens
from tree_sitter import Point

from honest_test import parse_source
from honest_test.analyze import _number_mutants, read_numeric_inventory

_SOURCE = '0x0FFF\n0O_17\n0B_11\n'
_EXPECTED = [
    {
        "span": {"start_byte": 0, "end_byte": 6},
        "location": f"{Point(0, 0)}-{Point(0, 6)}",
        "change_kind": "number_shift",
        "original": '0x0FFF',
        "replacement": '4094',
    },
    {
        "span": {"start_byte": 0, "end_byte": 6},
        "location": f"{Point(0, 0)}-{Point(0, 6)}",
        "change_kind": "number_shift",
        "original": '0x0FFF',
        "replacement": '4096',
    },
    {
        "span": {"start_byte": 7, "end_byte": 12},
        "location": f"{Point(1, 0)}-{Point(1, 5)}",
        "change_kind": "number_shift",
        "original": '0O_17',
        "replacement": '14',
    },
    {
        "span": {"start_byte": 7, "end_byte": 12},
        "location": f"{Point(1, 0)}-{Point(1, 5)}",
        "change_kind": "number_shift",
        "original": '0O_17',
        "replacement": '16',
    },
    {
        "span": {"start_byte": 13, "end_byte": 18},
        "location": f"{Point(2, 0)}-{Point(2, 5)}",
        "change_kind": "number_shift",
        "original": '0B_11',
        "replacement": '2',
    },
    {
        "span": {"start_byte": 13, "end_byte": 18},
        "location": f"{Point(2, 0)}-{Point(2, 5)}",
        "change_kind": "number_shift",
        "original": '0B_11',
        "replacement": '4',
    },
]


def run() -> list[str]:
    root = parse_source(_SOURCE)
    actual = _number_mutants(root, read_numeric_inventory(root))
    if actual != _EXPECTED:
        return [f"expected {_EXPECTED!r}, got {actual!r}"]
    return []
