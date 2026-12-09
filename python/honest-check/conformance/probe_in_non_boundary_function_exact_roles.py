# scenario: in_non_boundary_function uses the nearest function start byte for split roles
# inherits: hd=python/honest-check/honest-check.hd::in_non_boundary_function -> feature=specs/features/honest-check.feature::in_non_boundary_function uses the nearest function start byte for split roles
"""Check the nearest enclosing function against exact definition roles."""

from honest_check import in_non_boundary_function
from honest_check.context import assemble_context, read_parsed_tree, root_of


def probe_in_non_boundary_function_exact_roles() -> list[str]:
    """Only the outer assignment has a door with the reader role at byte zero."""
    source = b"def load():\n    outer = 1\n    def load():\n        inner = 2\n"
    parsed = read_parsed_tree(source, "python")
    match parsed:
        case {"err": failure}:
            return [f"expected a Python parse, got {failure!r}"]
    root = root_of(parsed)
    match root.has_error:
        case True:
            return ["expected a clean Python parse"]

    context = assemble_context(root, source, "roles.py", {})
    assignments = list(filter(lambda node: node.type == "assignment", context["nodes"]))
    match assignments:
        case [outer, inner]:
            cases = [
                ({0: "reader"}, "outer", outer, False),
                ({0: "reader"}, "inner", inner, True),
                ({}, "outer", outer, True),
                ({}, "inner", inner, True),
            ]
        case _:
            return [f"expected two assignment nodes, got {len(assignments)}"]

    failures = []
    for roles, label, node, expected in cases:
        actual = in_non_boundary_function({**context, "roles": roles}, node)
        match actual is expected:
            case False:
                failures.append(
                    f"in_non_boundary_function({label}, roles={roles!r}) "
                    f"returned {actual!r}, expected {expected!r}"
                )
    return failures
