# scenario: _read_all preserves raw backslashes and decodes ordinary escapes
# inherits: hd=python/honest-check/honest-check.hd::_read_all -> feature=specs/features/honest-check.feature::_read_all preserves raw backslashes and decodes ordinary escapes

from honest_check import build_context
from honest_check.crossing import _read_all, empty_rule_config


def probe_read_all_string_escapes() -> list[str]:
    """_read_all preserves raw backslashes and decodes ordinary escapes."""
    cases = [
        (br'__all__ = [r"\n", "\n", "\xff"]' + b"\n", {"\\n", "\n", "ÿ"}),
    ]
    failures = []
    for source, expected in cases:
        context = build_context(source, "exports.py", empty_rule_config())
        actual = _read_all(context)
        match actual != expected:
            case True:
                failures.append(f"_read_all({source!r}) expected {sorted(expected)!r}, got {actual!r}")
    return failures
