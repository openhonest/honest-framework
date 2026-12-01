# scenario: read_parsed_tree keeps grammar recovery and parser failures distinct
# inherits: hd=python/honest-check/honest-check.hd::read_parsed_tree -> feature=specs/features/honest-check.feature::read_parsed_tree keeps grammar recovery and parser failures distinct
"""Check the grammar reader with recovered Python and an unsupported grammar."""

from honest_check.context import read_parsed_tree
from honest_parse import parse
from tree_sitter import Tree


def probe_read_parsed_tree_contract():
    """Keep recovery in a tree and preserve the unsupported-grammar fault."""
    source = b'# caf\xc3\xa9\n__all__ = ["read", "write", "read"]\nbroken =\n'
    cases = [
        {
            "given": {"source": source, "grammar": "python"},
            "expect": (
                b'# caf\xc3\xa9\n__all__ = ["read", "write", "read"]\nbroken =\n',
                0,
                53,
                True,
                ((44, 52),),
            ),
            "failure": "read_parsed_tree(python) must return the recovered tree over all 53 bytes",
        },
        {
            "given": {"source": source, "grammar": "unknown-grammar"},
            "expect": parse(source, "unknown-grammar"),
            "failure": "read_parsed_tree(unknown-grammar) must preserve the parser's full fault envelope",
        },
    ]
    bad = []
    for case in cases:
        result = read_parsed_tree(**case["given"])
        observed = result
        if isinstance(result, Tree):
            root = result.root_node
            recovery = tuple(
                (child.start_byte, child.end_byte)
                for child in root.named_children
                if child.type == "ERROR"
            )
            observed = (root.text, root.start_byte, root.end_byte, root.has_error, recovery)
        if observed != case["expect"]:
            bad.append(case["failure"])
    return bad
