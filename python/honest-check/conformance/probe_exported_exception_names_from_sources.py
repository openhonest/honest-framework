# scenario: exported_exception_names_from_sources returns only verified advertised exceptions
# inherits: hd=python/honest-check/honest-check.hd::exported_exception_names_from_sources -> feature=specs/features/honest-check.feature::exported_exception_names_from_sources returns only verified advertised exceptions
"""Check exception discovery at the raw-source boundary."""

from honest_check.crossing import exported_exception_names_from_sources


def probe_exported_exception_names_from_sources() -> list[str]:
    """Check each export-list disposition including a separate original initializer."""
    raw = (
        b"class DirectError(Exception): pass\r\n"
        b"from .errors import LocalError as PublicError\r\n"
        b"class Plain: pass\r\n"
        b'__all__ = ["DirectError", "PublicError", "Plain"]\r\n'
    )
    sources = [
        {"path": "pkg/errors.py", "text": b"class LocalError(Exception): pass\n"},
        {"path": "pkg/__init__.py", "text": raw},
    ]
    cases = [
        ("omitted export list", sources, b"", set()),
        ("invalid export list", sources, b'__all__ = ["Ghost", 1]\r\n', set()),
        ("literal empty export list", sources, b"__all__ = []\r\n", set()),
        ("verified CRLF initializer", sources, raw, {"DirectError", "PublicError"}),
        ("repeated same-path initializer", [*sources, sources[1]], raw, {"DirectError", "PublicError"}),
        ("lone-CR initializer", [], b'# comment\rclass DirectError(Exception): pass\r__all__=["DirectError"]\r', set()),
    ]

    failures: list[str] = []
    for label, binding_sources, export_source, expected in cases:
        actual = exported_exception_names_from_sources(binding_sources, export_source)
        match actual.__class__ is not set or actual != expected:
            case True:
                failures.append(f"{label}: expected {expected!r}, got {actual!r}")
    return failures
