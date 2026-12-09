# scenario: _declared_door reads the selected function's declared role
# inherits: hd=python/honest-check/honest-check.hd::_declared_door -> feature=specs/features/honest-check.feature::_declared_door reads the selected function's declared role
"""Check exact and legacy role maps against two same-name definitions."""

from honest_check.context import assemble_context, read_parsed_tree, root_of
from honest_check.decorators import _declared_door


def probe__declared_door() -> list[str]:
    """Read the declared door role directly on each parsed definition."""
    source = b"def load():\n    outer = 1\n    def load():\n        inner = 2\n"
    parsed = read_parsed_tree(source, "python")
    match parsed:
        case {"err": failure}:
            return [f"expected a Python parse, got {failure!r}"]
    root = root_of(parsed)
    match root.has_error:
        case True:
            return ["expected a clean Python parse"]

    outer = root.named_children[0]
    inner = outer.child_by_field_name("body").named_children[1]
    context = assemble_context(root, source, "roles.py", {})
    cases = [
        ({0: "reader"}, (True, False)),
        ({0: "boundary_in"}, (True, False)),
        ({0: "boundary_out"}, (True, False)),
        ({0: "link"}, (False, False)),
        ({1: "reader"}, (False, False)),
        ({}, (False, False)),
        ({"load": "reader"}, (True, True)),
        ({"other": "reader"}, (False, False)),
        ({"load": "link"}, (False, False)),
    ]
    failures = []
    for roles, (expected_outer, expected_inner) in cases:
        role_context = {**context, "roles": roles}
        actual_outer = _declared_door(role_context, outer)
        actual_inner = _declared_door(role_context, inner)
        match actual_outer is expected_outer and actual_inner is expected_inner:
            case False:
                failures.append(
                    f"_declared_door roles {roles!r}: expected {(expected_outer, expected_inner)!r}, "
                    f"got {(actual_outer, actual_inner)!r}"
                )
    return failures
