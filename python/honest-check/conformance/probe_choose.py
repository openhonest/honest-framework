# scenario: choose returns the value selected by either flag
# inherits: hd=python/honest-check/honest-check.hd::choose -> feature=specs/features/honest-check.feature::choose returns the value selected by either flag
"""Check both Boolean selections against the exact ordered lists."""

from honest_check._util import choose


def probe_choose() -> list[str]:
    """Return one failure for each flag that produces the wrong value."""
    when_true = ["data", "door"]
    when_false = ["worker"]
    cases = ((True, ["data", "door"]), (False, ["worker"]))
    failures = []
    for flag, expected in cases:
        actual = choose(flag, when_true, when_false)
        match actual == expected:
            case False:
                failures.append(f"choose({flag}): expected {expected!r}, got {actual!r}")
    return failures
