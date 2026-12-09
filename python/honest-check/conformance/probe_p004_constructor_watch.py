# scenario: _call_target_watched matches only supported static operation heads
# inherits: hd=python/honest-check/honest-check.hd::_call_target_watched -> feature=specs/features/honest-check.feature::_call_target_watched matches only supported static operation heads

from honest_check import build_context
from honest_check.rules import _call_target_watched


def probe_p004_constructor_watch():
    """Require both the supported constructor shape and membership in the watch."""
    cases = (
        (b"new XMLHttpRequest()", {"XMLHttpRequest"}, True),
        (b"new XMLHttpRequest()", {"WebSocket"}, False),
        (b"new WebSocket()", {"WebSocket"}, False),
    )
    failures = []
    for source, watch, expected in cases:
        context = build_context(source, "case.js", {})
        operation = next(filter(lambda node: node.type == "new_expression", context["nodes"]))
        actual = _call_target_watched(context, operation, watch)
        match actual == expected:
            case False:
                failures.append(f"{source!r} with {watch!r}: got {actual!r}, expected {expected!r}")
    return failures
