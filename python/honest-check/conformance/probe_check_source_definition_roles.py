# scenario: check_source runs per-file rules with exact definition roles
# inherits: hd=python/honest-check/honest-check.hd::check_source -> feature=specs/features/honest-check.feature::check_source runs per-file rules with exact definition roles
"""Exercise the per-file catch rule with an exact definition-role map."""

from honest_check import check_source
from honest_check.context import assemble_context, build_context, read_parsed_tree, root_of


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
    return failures + _orchestrator_role_calls()


def _orchestrator_role_calls() -> list[str]:
    source = (
        b"def helper(): return 1\n"
        b"def inner(): return helper()\n"
        b"def outer(): return inner(), helper()\n"
        b"def container():\n"
        b"    def shadow(): return 2\n"
        b"    return shadow()\n"
        b"def unrelated(): return shadow()\n"
    )
    path = "roles.py"
    roles = {
        source.index(b"def " + name): "orchestrator"
        for name in (b"inner", b"outer", b"shadow", b"unrelated")
    }
    findings = check_source(build_context(source, path, {}), roles)
    observed = [
        (finding["source_location"], finding["message"])
        for finding in findings
        if finding["rule_id"] == "HC-OR001"
    ]
    expected = [(
        "roles.py:3:21",
        "Orchestrator 'outer' calls orchestrator 'inner'. Extract shared behavior into a pure helper or a chain.",
    )]
    return [] if observed == expected else [f"Declared orchestrator calls: expected {expected!r}, got {observed!r}"]
