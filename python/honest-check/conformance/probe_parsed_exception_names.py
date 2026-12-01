# scenario: parsed_exception_names
# inherits: hd=python/honest-check/honest-check.hd::parsed_exception_names -> feature=specs/features/honest-check.feature::parsed_exception_names
"""Check direct exception bindings and byte-identical origin for an imported alias."""

from honest_check import build_context
from honest_check.crossing import export_inputs, parsed_exception_names
from honest_check.diagnostics import NOTHING


def probe_parsed_exception_names() -> list[str]:
    """An LF-only package initializer preserves direct evidence but loses the alias."""
    raw = (
        b"class DirectError(Exception): pass\r\n"
        b"from .errors import LocalError as PublicError\r\n"
        b"class Plain: pass\r\n"
        b'__all__ = ["DirectError", "PublicError", "Plain"]\r\n'
    )
    lf = raw.replace(b"\r\n", b"\n")
    original = build_context(raw, "pkg/__init__.py", {})
    normalized = build_context(lf, "exports.py", {})
    errors = build_context(b"class LocalError(Exception): pass\n", "pkg/errors.py", {})
    lf_initializer = build_context(lf, "pkg/__init__.py", {})
    initializer = export_inputs(original, normalized, NOTHING)
    cases = [
        ("byte-identical initializer", [original, errors], {"DirectError", "PublicError"}),
        ("LF package initializer", [lf_initializer, errors], {"DirectError"}),
    ]

    failures = []
    for label, contexts, expected in cases:
        actual = parsed_exception_names(contexts, initializer)
        match actual != expected:
            case True:
                failures.append(f"{label}: expected {sorted(expected)!r}, got {sorted(actual)!r}")
    return failures
