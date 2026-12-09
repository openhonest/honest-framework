# scenario: _first_ctx
# inherits: hd=python/honest-check/honest-check.hd::_first_ctx -> feature=specs/features/honest-check.feature::_first_ctx
"""Check package anchor selection over supplied source contexts."""

from itertools import compress

from honest_check import build_context
from honest_check.crossing import _first_ctx


def probe__first_ctx() -> list[str]:
    """Return failures for the first supplied context and the empty package."""
    first = build_context(b"pass\n", "pkg/z_first.py", {"HC-OR003": {"min_run": 5}})
    second = build_context(b"value = 1\n", "pkg/a_second.py", {})
    cases = [
        {
            "given": {"contexts": [first, second]},
            "expect": first,
            "failure": "_first_ctx must return the supplied pkg/z_first.py context",
        },
        {
            "given": {"contexts": [second, first]},
            "expect": second,
            "failure": "_first_ctx must return the supplied pkg/a_second.py context",
        },
        {
            "given": {"contexts": []},
            "expect": None,
            "failure": "_first_ctx must return None for an empty package",
        },
    ]
    failures = []
    for case in cases:
        actual = _first_ctx(**case["given"])
        failures.extend(compress([case["failure"]], [actual != case["expect"]]))
    return failures
