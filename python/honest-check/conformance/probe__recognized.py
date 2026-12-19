# scenario: _recognized
# inherits: hd=python/honest-check/honest-check-command.hd::_recognized -> feature=specs/features/honest-check.feature::_recognized
"""Check discovery eligibility against the parser registry's recognized suffixes."""

from itertools import compress

from honest_check.boundary import _recognized


def probe__recognized() -> list[str]:
    """Accept recognized code and PHP, and reject .ts, .tsx, and an extensionless path."""
    cases = (
        ("svc/handler.py", True),
        ("svc/other.php", True),
        ("svc/provider.ts", False),
        ("svc/view.tsx", False),
        ("svc/provider", False),
    )
    results = [(path, expected, _recognized(path)) for path, expected in cases]
    messages = [
        f"_recognized({path!r}) returned {actual!r}, expected {expected!r}"
        for path, expected, actual in results
    ]
    mismatches = [actual is not expected for _, expected, actual in results]
    return list(compress(messages, mismatches))
