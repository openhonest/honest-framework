# scenario: _recognized
# inherits: hd=python/honest-check/honest-check-command.hd::_recognized -> feature=specs/features/honest-check.feature::_recognized
"""Check discovery eligibility with the parser registry and TypeScript extras."""

from itertools import compress

from honest_check.boundary import _recognized


def probe__recognized() -> list[str]:
    """Accept both TypeScript suffixes and PHP, and reject an extensionless path."""
    cases = (
        ("svc/provider.ts", True),
        ("svc/view.tsx", True),
        ("svc/other.php", True),
        ("svc/provider", False),
    )
    results = [(path, expected, _recognized(path)) for path, expected in cases]
    messages = [
        f"_recognized({path!r}) returned {actual!r}, expected {expected!r}"
        for path, expected, actual in results
    ]
    mismatches = [actual is not expected for _, expected, actual in results]
    return list(compress(messages, mismatches))
