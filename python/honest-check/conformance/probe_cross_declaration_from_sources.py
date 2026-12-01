# scenario: cross_declaration_from_sources preserves diagnostic source provenance on recovered Python
# inherits: hd=python/honest-check/honest-check.hd::cross_declaration_from_sources -> feature=specs/features/honest-check.feature::cross_declaration_from_sources preserves diagnostic source provenance on recovered Python
"""Check package anchors, recovered definition spans, and invalid export locations."""

from collections import Counter
from itertools import compress

from honest_check import crossing
from honest_design import read_hd


def probe_cross_declaration_from_sources() -> list[str]:
    """Compare complete finding records with multiplicity, regardless of order."""
    cross = vars(crossing).get("cross_declaration_from_sources")
    match cross:
        case None:
            return ["cannot import name 'cross_declaration_from_sources' from 'honest_check.crossing'"]

    parsed = read_hd(
        'module example\n'
        '  fn combine : (left: int) -> int note "combines values"\n'
    )
    declaration, = parsed["ok"]["modules"]
    empty_parsed = read_hd(b"module demo\n  layer correctness\n".decode("utf-8"))
    empty_declaration, = empty_parsed["ok"]["modules"]
    sources = [
        {"path": "pkg/first.py", "text": b"pass\n"},
        {
            "path": "pkg/worker",
            "text": b"# caf\xc3\xa9\ndef combine(left, right): return left + right\nbroken =\n",
        },
    ]
    exports = b'__all__ = ["combine", "Ghost"]\n'
    invalid_exports = b'__all__ = ["Ghost", 1]\r\n'
    exact_initializer = {"path": "pkg/__init__.py", "text": invalid_exports}
    lf_initializer = {"path": "pkg/__init__.py", "text": b'__all__ = ["Ghost", 1]\n'}

    ghost = {
        "rule_id": "HC-REF005",
        "severity": "error",
        "source_location": "pkg/first.py",
        "message": "the declaration names Ghost, which the code defines nowhere",
        "context": "",
        "fixable": False,
    }
    arity = {
        "rule_id": "HC-REF005",
        "severity": "error",
        "source_location": "pkg/worker:2:1",
        "message": "'combine' is declared with 1 parameters and defined with 2",
        "context": "def combine(left, right): return left + right",
        "fixable": False,
    }
    invalid_list = {
        "rule_id": "HC-REF005",
        "severity": "error",
        "source_location": "pkg/__init__.py",
        "message": "the package initializer requires one literal export list in __all__",
        "context": "",
        "fixable": False,
    }
    cases = [
        ("recovered Python under HC-REF005", sources, declaration, exports, ["HC-REF005"], [ghost, arity]),
        ("recovered Python under HC-R003", sources, declaration, exports, ["HC-R003"], []),
        (
            "byte-identical initializer", [*sources, exact_initializer], declaration,
            invalid_exports, ["HC-REF005"], [invalid_list, arity],
        ),
        (
            "LF-only initializer match", [*sources, lf_initializer], declaration,
            invalid_exports, ["HC-REF005"], [dict(invalid_list, source_location="pkg"), arity],
        ),
        (
            "no source paths", [], declaration, invalid_exports, ["HC-REF005"],
            [dict(invalid_list, source_location="__init__.py")],
        ),
        ("empty sources and omitted exports", [], empty_declaration, b"", [], []),
    ]
    failures = []
    for label, package_sources, package_declaration, export_source, rules, expected in cases:
        observed = cross(package_sources, package_declaration, export_source, rules)
        match observed:
            case list():
                observed_counts = Counter(tuple(sorted(item.items())) for item in observed)
            case _:
                observed_counts = None
        expected_counts = Counter(tuple(sorted(item.items())) for item in expected)
        failures.extend(compress(
            [f"{label}: expected {expected!r}, got {observed!r}"],
            [observed_counts != expected_counts],
        ))
    return failures
