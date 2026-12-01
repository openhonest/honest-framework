# scenario: grammar_for_path
# inherits: hd=python/honest-check/honest-check.hd::grammar_for_path -> feature=specs/features/honest-check.feature::grammar_for_path
from itertools import compress

from honest_check.context import grammar_for_path

_CASES = (
    {"given": {"path": "src/check.js"}, "expect": "javascript"},
    {"given": {"path": "src/check.unrecognized"}, "expect": "python"},
)


def probe_grammar_for_path() -> list[str]:
    """A JavaScript suffix selects javascript, and a suffix miss selects python."""
    actuals = [grammar_for_path(**case["given"]) for case in _CASES]
    failures = [
        f"grammar_for_path({case['given']['path']!r}) "
        f"returned {actual!r}, expected {case['expect']!r}"
        for case, actual in zip(_CASES, actuals, strict=True)
    ]
    mismatches = [
        actual != case["expect"]
        for case, actual in zip(_CASES, actuals, strict=True)
    ]
    return list(compress(failures, mismatches))
