# scenario: check_parsed_roles reaches a recovered function through a cross-file dispatch table
# inherits: hd=python/honest-check/honest-check.hd::check_parsed_roles -> feature=specs/features/honest-check.feature::check_parsed_roles reaches a recovered function through a cross-file dispatch table
"""Exercise role reachability over clean and recovered Python contexts."""

from itertools import compress

from honest_check import crossing
from honest_check.context import assemble_context, read_parsed_tree, root_of
from honest_check.crossing import empty_rule_config
from honest_check.diagnostics import NOTHING
from honest_design import read_hd


def probe_check_parsed_roles() -> list[str]:
    """Follow a declaration root across files and stand down without roots."""
    check = vars(crossing).get("check_parsed_roles")
    match check:
        case None:
            return ["cannot import name 'check_parsed_roles' from 'honest_check.crossing'"]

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
    declaration, = read_hd(
        "module demo\n  layer correctness\n  fn run : (kind: str) -> int\n"
    )["ok"]["modules"]
    expected = [
        {
            "rule_id": "HC-R001",
            "severity": "error",
            "source_location": "pkg/work.py:3:1",
            "message": "orphan function: no role, not reachable",
            "context": "def stranded(): pass",
            "fixable": False,
        },
    ]
    declared_findings = check(contexts, declaration)
    no_role_findings = check(contexts, NOTHING)
    return list(compress(
        (
            f"fixture root recovery: expected [False, True], got {root_errors!r}",
            f"declared run: expected {expected!r}, got {declared_findings!r}",
            f"no role roots: expected [], got {no_role_findings!r}",
        ),
        (
            root_errors != [False, True],
            declared_findings != expected,
            no_role_findings != [],
        ),
    ))
