# scenario: _emit_orphans follows cross-file dispatch and anchors the unreachable definition
# inherits: hd=python/honest-check/honest-check.hd::_emit_orphans -> feature=specs/features/honest-check.feature::_emit_orphans follows cross-file dispatch and anchors the unreachable definition
"""Verify the orphan diagnostic for a recovered cross-file dispatch fixture."""

from itertools import compress

from honest_check.context import assemble_context, read_parsed_tree, root_of
from honest_check.crossing import _emit_orphans, _role_entries, empty_rule_config


def probe__emit_orphans() -> list[str]:
    """Report only the unreachable definition at its owning source location."""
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
    root_errors = [context["root"].has_error for context in contexts]

    entries = _role_entries(contexts)
    names = [entry["name"] for entry in entries]

    cases = [
        {
            "given": (contexts, entries, {"run"}),
            "expect": [
                {
                    "rule_id": "HC-R001",
                    "severity": "error",
                    "source_location": "pkg/work.py:3:1",
                    "message": "orphan function: no role, not reachable",
                    "context": "def stranded(): pass",
                    "fixable": False,
                },
            ],
        },
    ]
    results = [
        (_emit_orphans(*case["given"]), case["expect"])
        for case in cases
    ]
    checks = [
        ("fixture root recovery", root_errors, [False, True]),
        ("fixture entries", names, ["run", "picked", "stranded"]),
        *(("_emit_orphans", actual, expected) for actual, expected in results),
    ]
    return list(compress(
        (f"{label}: expected {expected!r}, got {actual!r}" for label, actual, expected in checks),
        (actual != expected for _, actual, expected in checks),
    ))
