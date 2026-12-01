# scenario: root_of
# inherits: hd=python/honest-check/honest-check.hd::root_of -> feature=specs/features/honest-check.feature::root_of
"""Check that root_of preserves the recovered parser root."""

from itertools import compress

from honest_check.context import root_of
from honest_parse import parse


def probe_root_of():
    """Return failures for the original root and its recovery span."""
    cases = [
        {
            "given": {
                "source": b'# caf\xc3\xa9\n__all__ = ["read", "write", "read"]\nbroken =\n',
                "language": "python",
            },
            "expect_root": ("module", True, 0, 53),
            "expect_error": ("ERROR", 44, 52),
        },
    ]
    failures = []
    for case in cases:
        tree = parse(**case["given"])
        expected_root = tree.root_node
        actual = root_of(tree=tree)
        # Tree-sitter can return distinct Python wrappers for the same node.
        observed_root = (
            getattr(actual, "type", None),
            getattr(actual, "has_error", None),
            getattr(actual, "start_byte", None),
            getattr(actual, "end_byte", None),
        )
        children = [
            (child.type, child.start_byte, child.end_byte)
            for child in getattr(actual, "named_children", ())
        ]
        error_type, start, end = case["expect_error"]
        failures.extend(compress(
            (
                "root_of must return the supplied tree's root_node",
                f"root_of expected root {case['expect_root']!r}, got {observed_root!r}",
                f"root_of must retain the {error_type} node at {(start, end)!r}",
            ),
            (
                actual != expected_root,
                observed_root != case["expect_root"],
                case["expect_error"] not in children,
            ),
        ))
    return failures
