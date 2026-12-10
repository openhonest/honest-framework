# scenario: _number_mutants keeps decimal token spans separate from unary signs
# inherits: hd=python/honest-test/honest-test.hd::_number_mutants -> feature=specs/features/honest-test.feature::_number_mutants keeps decimal token spans separate from unary signs
from tree_sitter import Point

from honest_test import parse_source
from honest_test.analyze import _number_mutants, read_numeric_inventory

_SOURCE = '000\n-1_000\n'
_EXPECTED = [
    {
        "span": {"start_byte": 0, "end_byte": 3},
        "location": f"{Point(0, 0)}-{Point(0, 3)}",
        "change_kind": "number_shift",
        "original": '000',
        "replacement": '(-1)',
    },
    {
        "span": {"start_byte": 0, "end_byte": 3},
        "location": f"{Point(0, 0)}-{Point(0, 3)}",
        "change_kind": "number_shift",
        "original": '000',
        "replacement": '1',
    },
    {
        "span": {"start_byte": 5, "end_byte": 10},
        "location": f"{Point(1, 1)}-{Point(1, 6)}",
        "change_kind": "number_shift",
        "original": '1_000',
        "replacement": '999',
    },
    {
        "span": {"start_byte": 5, "end_byte": 10},
        "location": f"{Point(1, 1)}-{Point(1, 6)}",
        "change_kind": "number_shift",
        "original": '1_000',
        "replacement": '1001',
    },
]


def run() -> list[str]:
    root = parse_source(_SOURCE)
    actual = _number_mutants(root, read_numeric_inventory(root))
    if actual != _EXPECTED:
        return [f"expected {_EXPECTED!r}, got {actual!r}"]
    return []
