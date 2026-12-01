# scenario: _role_entries retains ordered definitions and their owning contexts
# inherits: hd=python/honest-check/honest-check.hd::_role_entries -> feature=specs/features/honest-check.feature::_role_entries retains ordered definitions and their owning contexts
"""Check ordered, source-owned function entries across clean and recovered roots."""

from itertools import compress

from honest_check.context import assemble_context, read_parsed_tree, root_of
from honest_check.crossing import _role_entries, empty_rule_config


def probe__role_entries() -> list[str]:
    """Retain each definition node and its original context in source order."""
    sources = [
        ("pkg/entry", b"def run(kind): return handlers[kind]\n"),
        (
            "pkg/work.py",
            b'# caf\xc3\xa9\n'
            b'def picked(): pass\n'
            b'def stranded(): pass\n'
            b'handlers = {"only": picked, "literal": 1}\n'
            b'unused = {"x": stranded}\n'
            b'broken =\n',
        ),
    ]
    contexts = [
        assemble_context(root_of(read_parsed_tree(source, "python")), source, path, empty_rule_config())
        for path, source in sources
    ]
    entry, work = contexts
    expected = [
        ("run", "pkg/entry", 0, 36),
        ("picked", "pkg/work.py", 8, 26),
        ("stranded", "pkg/work.py", 27, 47),
    ]
    entries = _role_entries(contexts)
    actual = [
        (item["name"], item["ctx"]["path"], item["fdef"].start_byte, item["fdef"].end_byte)
        for item in entries
    ]
    actual_nodes = [item["fdef"] for item in entries]
    expected_nodes = [
        entry["root"].named_children[0],
        work["root"].named_children[1],
        work["root"].named_children[2],
    ]
    expected_contexts = [entry, work, work]
    return list(compress(
        (
            "expected a clean entry root and a recovered work root",
            f"_role_entries expected {expected!r}, got {actual!r}",
            "_role_entries must return the definition nodes from the supplied roots in order",
            "_role_entries must return the original owning contexts in order",
        ),
        (
            [context["root"].has_error for context in contexts] != [False, True],
            actual != expected,
            actual_nodes != expected_nodes,
            len(entries) != len(expected_contexts) or any(
                item["ctx"] is not context for item, context in zip(entries, expected_contexts)
            ),
        ),
    ))
