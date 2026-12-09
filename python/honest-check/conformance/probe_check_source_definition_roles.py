# scenario: check_source runs per-file rules with exact definition roles
# inherits: hd=python/honest-check/honest-check.hd::check_source -> feature=specs/features/honest-check.feature::check_source runs per-file rules with exact definition roles
"""Exercise the per-file catch rule with an exact definition-role map."""

from honest_check import check_source
from honest_check.context import assemble_context, read_parsed_tree, root_of


def probe_check_source_definition_roles() -> list[str]:
    """Require the catch exemption only at the function's exact start byte."""
    source = b"def load():\n    try:\n        pass\n    except ValueError:\n        pass\n"
    path = "catch.py"
    parsed = read_parsed_tree(source, "python")
    match parsed:
        case {"err": failure}:
            return [f"expected a Python parse for {path}, got {failure!r}"]
    root = root_of(parsed)
    match root.has_error:
        case True:
            return [f"expected a clean Python parse for {path}"]

    context = assemble_context(root, source, path, {})
    # A legacy role would exempt this catch if an exact-map miss fell back to its name.
    context = {**context, "roles": {"load": "reader"}}
    finding = {
        "rule_id": "HC-P002",
        "severity": "error",
        "source_location": "catch.py:2:5",
        "message": "exception caught in a non-boundary function",
        "context": "    try:",
        "fixable": False,
    }
    cases = [
        ("exact byte", {0: "reader"}, []),
        ("empty map", {}, [finding]),
        ("wrong byte", {1: "reader"}, [finding]),
    ]
    failures = []
    for label, roles, expected in cases:
        diagnostics = check_source(context=context, declaration=roles)
        observed = list(filter(lambda diagnostic: diagnostic["rule_id"] == "HC-P002", diagnostics))
        match observed == expected:
            case False:
                failures.append(f"check_source ({label}): expected {expected!r}, got {observed!r}")
    return failures
