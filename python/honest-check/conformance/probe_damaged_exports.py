# scenario: _read_all returns NOTHING when recovery leaves damaged export evidence
# inherits: hd=python/honest-check/honest-check.hd::_read_all -> feature=specs/features/honest-check.feature::_read_all returns NOTHING when recovery leaves damaged export evidence
"""Check damaged and intact literal exports in recovered Python trees."""

from honest_check import NOTHING, build_context
from honest_check.crossing import _read_all

_CASES = (
    (
        "missing closing bracket",
        b'__all__ = ["read"; other = 0\n',
        (True, [(True, 0, 17, "list", [(True, 17, 17)])], []),
        NOTHING,
    ),
    (
        "intact control",
        b'# caf\xc3\xa9\n__all__ = ["read", "write", "read"]\nbroken =\n',
        (True, [(False, 8, 43, "list", [(False, 42, 43)])], [(44, 52)]),
        {"read", "write"},
    ),
)


def probe_damaged_exports():
    """Return failures for damaged export evidence and the intact control."""
    failures = []
    for label, source, expected_shape, expected in _CASES:
        context = build_context(source, "exports.py", {})
        if "root" not in context:
            failures.append(f"_read_all {label}: could not build CheckContext: {context!r}")
            continue

        root = context["root"]
        assignments = []
        for statement in root.named_children:
            if statement.type != "expression_statement":
                continue
            for assignment in statement.named_children:
                if assignment.type != "assignment":
                    continue
                left = assignment.child_by_field_name("left")
                if left is None or left.text != b"__all__":
                    continue
                value = assignment.child_by_field_name("right")
                if value is None:
                    continue
                brackets = [
                    (token.is_missing, token.start_byte, token.end_byte)
                    for token in value.children
                    if token.type == "]"
                ]
                assignments.append(
                    (assignment.has_error, assignment.start_byte, assignment.end_byte, value.type, brackets)
                )
        errors = [(node.start_byte, node.end_byte) for node in root.named_children if node.type == "ERROR"]
        shape = (root.has_error, assignments, errors)
        if shape != expected_shape:
            failures.append(f"_read_all {label}: recovered shape {shape!r}, expected {expected_shape!r}")
            continue

        actual = _read_all(context)
        if actual != expected:
            actual_display = sorted(actual) if isinstance(actual, set) else actual
            expected_display = sorted(expected) if isinstance(expected, set) else expected
            failures.append(f"_read_all {label}: got {actual_display!r}, expected {expected_display!r}")
    return failures
