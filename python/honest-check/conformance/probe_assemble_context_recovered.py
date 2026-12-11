# scenario: assemble_context preserves byte spans on a recovered tree
# inherits: hd=python/honest-check/honest-check.hd::assemble_context -> feature=specs/features/honest-check.feature::assemble_context preserves byte spans on a recovered tree
from itertools import compress

from honest_check.context import assemble_context
from honest_parse import read_root_node, walk

_CASES = [
    {
        "language": "python",
        "given": {
            "source": b'# caf\xc3\xa9\n__all__ = ["read", "write", "read"]\nbroken =\n',
            "path": "exports.py",
            "rule_config": {},
        },
        "expect": {
            "has_error": True,
            "spans": {
                "module": [(0, 53)],
                "assignment": [(8, 43)],
                "list": [(18, 43)],
                "ERROR": [(44, 52)],
            },
            "aliases": {},
            "roles": {},
            "rule_config": {},
        },
    },
]


def probe_assemble_context_recovered() -> list[str]:
    """Preserve the recovered root, its nodes and their exact byte spans."""
    bad = []
    for case in _CASES:
        given = case["given"]
        expected = case["expect"]
        root = read_root_node(given["source"], case["language"])
        expected_nodes = walk(root)
        got = assemble_context(root=root, **given)
        bad.extend(compress(
            (
                "assemble_context did not preserve the supplied root",
                "assemble_context nodes differ from the supplied root's walk",
            ),
            (got["root"] is not root, got["nodes"] != expected_nodes),
        ))

        if got["rule_config"] is given["rule_config"]:
            bad.append("assemble_context should own a separate settings map")

        spans = {kind: [] for kind in expected["spans"]}
        for node in got["nodes"]:
            spans.setdefault(node.type, []).append((node.start_byte, node.end_byte))
        observed = {
            "source": got["source"],
            "path": got["path"],
            "has_error": got["root"].has_error,
            "spans": {kind: spans[kind] for kind in expected["spans"]},
            "aliases": got["aliases"],
            "roles": got["roles"],
            "rule_config": got["rule_config"],
        }
        expected_fields = {"source": given["source"], "path": given["path"], **expected}
        bad.extend(compress(
            (
                f"assemble_context {field}: got {observed[field]!r}, expected {value!r}"
                for field, value in expected_fields.items()
            ),
            (observed[field] != value for field, value in expected_fields.items()),
        ))
    return bad
