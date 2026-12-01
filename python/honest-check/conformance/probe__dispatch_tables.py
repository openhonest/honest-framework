# scenario: _dispatch_tables unions qualifying targets across colliding table names
# inherits: hd=python/honest-check/honest-check.hd::_dispatch_tables -> feature=specs/features/honest-check.feature::_dispatch_tables unions qualifying targets across colliding table names
"""Check dispatch tables in recovered code and across colliding files."""

from itertools import compress

from honest_check.context import assemble_context, read_parsed_tree, root_of
from honest_check.crossing import _dispatch_tables, empty_rule_config


def probe__dispatch_tables() -> list[str]:
    """Keep qualifying targets from recovered and colliding assignments."""
    cases = [
        (
            "recovered workspace",
            [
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
            ],
            [False, True],
            {"run", "picked", "stranded"},
            {"handlers": {"picked"}, "unused": {"stranded"}},
        ),
        (
            "collision across files",
            [
                ("pkg/first.py", b'handlers = {"a": picked}\n'),
                ("pkg/second.py", b'handlers = {"b": stranded, "literal": 1}\n'),
            ],
            None,
            {"picked", "stranded"},
            {"handlers": {"picked", "stranded"}},
        ),
    ]
    failures = []
    for label, sources, expected_errors, names, expected in cases:
        contexts = [
            assemble_context(
                root_of(read_parsed_tree(source, "python")), source, path, empty_rule_config()
            )
            for path, source in sources
        ]
        root_errors = [context["root"].has_error for context in contexts]
        tables = _dispatch_tables(contexts, names)
        failures.extend(compress(
            (
                f"{label}: unexpected parser recovery",
                f"{label}: qualified dispatch targets differ from expected",
            ),
            (expected_errors is not None and root_errors != expected_errors, tables != expected),
        ))
    return failures
