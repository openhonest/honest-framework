# scenario: _dispatch_tables omits a named dictionary with zero known targets
# inherits: hd=python/honest-check/honest-check.hd::_dispatch_tables -> feature=specs/features/honest-check.feature::_dispatch_tables omits a named dictionary with zero known targets
from itertools import compress

from honest_check.context import assemble_context, read_parsed_tree, root_of
from honest_check import build_context
from honest_check.crossing import _dispatch_tables, _role_entries, empty_rule_config, role_names


def probe__dispatch_tables_omits_empty() -> list[str]:
    """Omit the named dictionary with zero known targets and retain the known target."""
    cases = [
        {
            "source": b'def picked(): pass\nignored = {"entry": unknown}\n',
            "names": {"picked"},
            "has_error": False,
            "expected": {},
        },
        {
            "source": b'def picked(): pass\nignored = {"entry": picked}\n',
            "names": {"picked"},
            "has_error": False,
            "expected": {"ignored": {"picked"}},
        },
    ]
    failures = []
    for case in cases:
        source = case["source"]
        root = root_of(read_parsed_tree(source, "python"))
        context = assemble_context(root, source, "pkg/ignored.py", empty_rule_config())
        observed = _dispatch_tables(contexts=[context], names=case["names"])
        failures.extend(compress(
            (
                f"{source!r}: expected has_error={case['has_error']!r}, got {root.has_error!r}",
                f"{source!r}: expected {case['expected']!r}, got {observed!r}",
            ),
            (root.has_error != case["has_error"], observed != case["expected"]),
        ))
    # PHP admits a function named True. The same spelling in a Python table
    # is a boolean, so it cannot dispatch to that cross-file function.
    php = build_context(b"<?php function True() { return 1; }", "pkg/provider.php", {})
    table = build_context(b'handlers = {"route": True}\n', "pkg/handlers.py", {})
    names = role_names(_role_entries([php, table]))
    observed = _dispatch_tables([php, table], names)
    failures.extend(compress(
        (
            f"expected the real function name True, got {names!r}",
            f"expected no dispatch target from a boolean, got {observed!r}",
        ),
        (names != {"True"}, observed != {}),
    ))
    return failures
