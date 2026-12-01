# scenario: _hc_p004 uses the nearest owner and its own boundary evidence
# inherits: hd=python/honest-check/honest-check.hd::_hc_p004 -> feature=specs/features/honest-check.feature::_hc_p004 uses the nearest owner and its own boundary evidence

from honest_check import build_context
from honest_check.rules import _hc_p004


def probe_p004_fallback_and_go_literal():
    """Distinguish watched calls, host-language fallback, and anonymous Go owners."""
    cases = (
        (
            "entry.ts",
            b'def read():\n    open("file")\n    print("logged")\n',
            "entry.ts:2:5",
            '    open("file")',
        ),
        (
            "entry.js",
            b'// ordinary comment\nfunction named() { fetch("/path"); }\n',
            "entry.js:2:20",
            'function named() { fetch("/path"); }',
        ),
        (
            "entry.go",
            b'package fixture\n'
            b'var file, err = os.Open("module")\n'
            b'func named() {\n'
            b'  fn := func() { os.Open("inside") }\n'
            b'  os.Open("outside")\n'
            b'}\n',
            "entry.go:5:3",
            '  os.Open("outside")',
        ),
    )
    failures = []
    for path, source, location, line in cases:
        context = build_context(source, path, {})
        expected = [{
            "rule_id": "HC-P004",
            "severity": "error",
            "message": "I/O inside a non-boundary function",
            "source_location": location,
            "context": line,
            "fixable": False,
        }]
        actual = _hc_p004(context)
        match actual == expected:
            case False:
                failures.append(f"{path}: got {actual!r}, expected {expected!r}")
    return failures
