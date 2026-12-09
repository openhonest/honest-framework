# scenario: role_names supplies all known function names for dispatch analysis
# inherits: hd=python/honest-check/honest-check.hd::role_names -> feature=specs/features/honest-check.feature::role_names supplies all known function names for dispatch analysis
"""Check name collection across clean and recovered Python contexts."""

from itertools import compress

from honest_check.context import assemble_context, read_parsed_tree, root_of
from honest_check.crossing import _role_entries, empty_rule_config, role_names


def probe_role_names() -> list[str]:
    """Collect every name supplied by the role entries for dispatch analysis."""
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
    entry_names = [entry["name"] for entry in entries]
    fixture_failures = list(compress(
        (
            f"fixture root recovery: expected [False, True], got {root_errors!r}",
            f"fixture entries: expected ['run', 'picked', 'stranded'], got {entry_names!r}",
        ),
        (
            root_errors != [False, True],
            entry_names != ["run", "picked", "stranded"],
        ),
    ))
    cases = [
        (entries, {"run", "picked", "stranded"}),
    ]
    return fixture_failures + [
        failure
        for supplied, expected in cases
        for failure in compress(
            ["role_names must return exactly the set containing run, picked, and stranded"],
            [role_names(supplied) != expected],
        )
    ]
