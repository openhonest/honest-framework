# scenario: cross_declaration_from_sources verifies a direct exception in a separate CRLF initializer
# inherits: hd=python/honest-check/honest-check.hd::cross_declaration_from_sources -> feature=specs/features/honest-check.feature::cross_declaration_from_sources verifies a direct exception in a separate CRLF initializer
"""Check an independently supplied CRLF initializer against the parsed declaration."""

from honest_check.crossing import cross_declaration_from_sources
from honest_design import read_hd


def probe_cross_declaration_separate_crlf_initializer() -> list[str]:
    """Report arity and any missing exception binding from the original bytes."""
    parsed = read_hd(
        'module demo\n'
        '  layer correctness\n'
        '  fn combine : (left: int) -> int raises DirectError note "Combines values."\n'
    )
    declaration, = parsed["ok"]["modules"]
    sources = [{"path": "pkg/worker.py", "text": b"def combine(left, right): return left + right\n"}]
    arity = {
        "rule_id": "HC-REF005",
        "severity": "error",
        "source_location": "pkg/worker.py:1:1",
        "message": "'combine' is declared with 1 parameters and defined with 2",
        "context": "def combine(left, right): return left + right",
        "fixable": False,
    }
    missing = {
        "rule_id": "HC-REF005",
        "severity": "error",
        "source_location": "pkg/worker.py",
        "message": "the declaration names DirectError, which the code defines nowhere",
        "context": "",
        "fixable": False,
    }
    cases = [
        ("CRLF", b'class DirectError(Exception): pass\r\n__all__ = ["DirectError"]\r\n', [arity]),
        ("lone CR", b'# comment\rclass DirectError(Exception): pass\r__all__=["DirectError"]\r', [missing, arity]),
    ]
    failures = []
    for label, export_source, expected in cases:
        actual = cross_declaration_from_sources(sources, declaration, export_source, ["HC-REF005"])
        match actual:
            case list():
                observed = sorted(actual, key=lambda finding: finding["source_location"])
            case _:
                observed = actual
        match observed == expected:
            case False:
                failures.append(f"{label}: expected {expected!r}, got {observed!r}")
    return failures
