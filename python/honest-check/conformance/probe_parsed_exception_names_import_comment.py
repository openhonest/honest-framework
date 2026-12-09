# scenario: parsed_exception_names verifies a parenthesized import alias with a comment
# inherits: hd=python/honest-check/honest-check.hd::parsed_exception_names -> feature=specs/features/honest-check.feature::parsed_exception_names verifies a parenthesized import alias with a comment

from honest_check import build_context
from honest_check.crossing import empty_rule_config, export_inputs, parsed_exception_names
from honest_check.diagnostics import NOTHING


def probe_parsed_exception_names_import_comment() -> list[str]:
    """Verify the public exception alias in a parenthesized import with a comment."""
    cases = [
        (
            b"from .errors import (\n"
            b"    # explanatory comment\n"
            b"    LocalError as PublicError,\n"
            b")\n"
            b'__all__ = ["PublicError"]\n',
            b"class LocalError(Exception): pass\n",
            {"PublicError"},
        ),
    ]
    failures = []
    for source, target, expected in cases:
        original = build_context(source, "pkg/__init__.py", empty_rule_config())
        normalized = build_context(source, "exports.py", empty_rule_config())
        errors = build_context(target, "pkg/errors.py", empty_rule_config())
        initializer = export_inputs(original, normalized, NOTHING)
        actual = parsed_exception_names([original, errors], initializer)
        match actual != expected:
            case True:
                failures.append(f"parenthesized import alias: expected {sorted(expected)!r}, got {actual!r}")
    return failures
