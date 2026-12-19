# scenario: _hc_p004 uses the nearest owner and its own boundary evidence
# inherits: hd=python/honest-check/honest-check.hd::_hc_p004 -> feature=specs/features/honest-check.feature::_hc_p004 uses the nearest owner and its own boundary evidence

from honest_check import build_context
from honest_check.rules import _hc_p004


def _error(source_location, context):
    return {
        "rule_id": "HC-P004",
        "severity": "error",
        "message": "I/O inside a non-boundary function",
        "source_location": source_location,
        "context": context,
        "fixable": False,
    }


def probe_p004_fallback_and_go_literal():
    """A watched operation is owned by its nearest named callable and exempted only by that owner's own boundary evidence, on recognized-suffix sources."""
    cases = (
        # Positive control: a watched call in a named, unmarked JavaScript
        # function fires exactly once, at the call.
        (
            "js named non-boundary fires",
            "entry.js",
            b'// ordinary comment\n'
            b'function named() { fetch("/path"); }\n',
            [_error("entry.js:2:20", 'function named() { fetch("/path"); }')],
        ),
        # Boundary control: the same function carrying its own
        # `// honest: boundary` comment immediately above is exempt, so the
        # identical watched call produces no finding.
        (
            "js boundary comment exempts its own function",
            "entry.js",
            b'// honest: boundary\n'
            b'function marked() { fetch("/path"); }\n',
            [],
        ),
        # Nearest-owner control on Go: the only finding is the os.Open directly
        # inside the named function. The module-scope os.Open sits outside any
        # named callable, and the os.Open inside the anonymous function literal
        # has that literal -- not the enclosing named function -- as its nearest
        # callable owner, so neither fires.
        (
            "go reports only the nearest named owner",
            "entry.go",
            b'package fixture\n'
            b'var file, err = os.Open("module")\n'
            b'func named() {\n'
            b'  fn := func() { os.Open("inside") }\n'
            b'  os.Open("outside")\n'
            b'}\n',
            [_error("entry.go:5:3", '  os.Open("outside")')],
        ),
    )
    failures = []
    for name, path, source, expected in cases:
        context = build_context(source, path, {})
        if context["root"].has_error:
            failures.append(f"{name}: context for {path} failed to parse: {context['root']!r}")
            continue
        actual = _hc_p004(context)
        if actual != expected:
            failures.append(f"{name}: _hc_p004({path}) -> {actual!r}, expected {expected!r}")
    return failures
