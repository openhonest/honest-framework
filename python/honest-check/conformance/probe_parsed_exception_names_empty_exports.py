# scenario: parsed_exception_names returns the empty set when no names are advertised
# inherits: hd=python/honest-check/honest-check.hd::parsed_exception_names -> feature=specs/features/honest-check.feature::parsed_exception_names returns the empty set when no names are advertised
"""Check absent and literal-empty export lists with a direct exception binding."""

from honest_check import build_context
from honest_check.crossing import export_inputs, parsed_exception_names
from honest_check.diagnostics import NOTHING


def probe_parsed_exception_names_empty_exports() -> list[str]:
    """Neither export-list case advertises the exception defined in the initializer."""
    cases = [
        ("absent __all__", b"class DirectError(Exception): pass\r\n", set()),
        ("literal-empty __all__", b"class DirectError(Exception): pass\r\n__all__ = []\r\n", set()),
    ]
    failures = []
    for label, raw, expected in cases:
        original = build_context(raw, "pkg/__init__.py", {})
        normalized = build_context(raw.replace(b"\r\n", b"\n"), "exports.py", {})
        initializer = export_inputs(original, normalized, NOTHING)
        actual = parsed_exception_names([original], initializer)
        match actual, actual == expected:
            case set(), True:
                pass
            case _:
                failures.append(f"{label}: expected {expected!r}, got {actual!r}")
    return failures
