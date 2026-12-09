# scenario: cross_parsed_declaration uses the defining file for package-wide diagnostics
# inherits: hd=python/honest-check/honest-check.hd::cross_parsed_declaration -> feature=specs/features/honest-check.feature::cross_parsed_declaration uses the defining file for package-wide diagnostics
# scenario: cross_parsed_declaration reports an invalid list at its resolved location without an original context
# inherits: hd=python/honest-check/honest-check.hd::cross_parsed_declaration -> feature=specs/features/honest-check.feature::cross_parsed_declaration reports an invalid list at its resolved location without an original context
"""Check definition spans, package anchors, and explicit rule selection."""

from collections import Counter
from itertools import compress

from honest_check import build_context
from honest_check import crossing
from honest_check.diagnostics import NOTHING
from honest_design import read_hd


def probe_cross_parsed_declaration() -> list[str]:
    """Check exact findings for valid and invalid exports and explicit rule selection."""
    cross = vars(crossing).get("cross_parsed_declaration")
    match cross:
        case None:
            return ["cannot import name 'cross_parsed_declaration' from 'honest_check.crossing'"]

    parsed = read_hd(
        'module example\n'
        '  fn combine : (left: int) -> int note "combines values"\n'
    )
    declaration, = parsed["ok"]["modules"]
    first = build_context(b"pass\n", "pkg/first.py", {})
    worker = build_context(
        b"# caf\xc3\xa9\ndef combine(left, right): return left + right\n", "pkg/worker.py", {},
    )
    export_source = b'__all__ = ["combine", "Ghost"]\n'
    initializer = {
        "original": build_context(export_source, "__init__.py", {}),
        "normalized": build_context(export_source, "exports.py", {}),
        "invalid_list_location": NOTHING,
    }
    invalid_initializer = {
        "original": NOTHING,
        "normalized": build_context(b'__all__ = ["Ghost", 1]\n', "exports.py", {}),
        "invalid_list_location": "pkg/__init__.py",
    }

    fields = ("rule_id", "severity", "source_location", "message", "context", "fixable")
    ghost = (
        "HC-REF005", "error", "pkg/first.py",
        "the declaration names Ghost, which the code defines nowhere", "", False,
    )
    arity = (
        "HC-REF005", "error", "pkg/worker.py:2:1",
        "'combine' is declared with 1 parameters and defined with 2",
        "def combine(left, right): return left + right", False,
    )
    invalid_list = (
        "HC-REF005", "error", "pkg/__init__.py",
        "the package initializer requires one literal export list in __all__", "", False,
    )
    cases = [
        ("valid exports", initializer, ["HC-REF005"], [ghost, arity]),
        ("valid exports", initializer, ["HC-R003"], []),
        ("invalid exports without original context", invalid_initializer, ["HC-REF005"], [invalid_list, arity]),
    ]
    failures = []
    for label, export_inputs, rules, expected in cases:
        findings = cross([first, worker], declaration, export_inputs, rules)
        observed = [tuple(finding[field] for field in fields) for finding in findings]
        failures.extend(compress(
            [f"{label} {rules!r}: expected {expected!r}, got {observed!r}"],
            [Counter(observed) != Counter(expected)],
        ))
    return failures
