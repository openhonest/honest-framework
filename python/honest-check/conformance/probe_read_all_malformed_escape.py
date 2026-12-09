# scenario: _read_all rejects a malformed escape in a listed string
# inherits: hd=python/honest-check/honest-check.hd::_read_all -> feature=specs/features/honest-check.feature::_read_all rejects a malformed escape in a listed string

from honest_check import build_context
from honest_check.crossing import _read_all, empty_rule_config


def probe_read_all_malformed_escape() -> list[str]:
    """_read_all rejects a malformed escape in a listed string and accepts the separate literal list."""
    cases = [
        (br'__all__ = ["\xZ1"]' + b"\n", None),
        (b'__all__ = ["read"]\n', {"read"}),
    ]
    failures = []
    for source, expected in cases:
        context = build_context(source, "exports.py", empty_rule_config())
        actual = _read_all(context)
        match actual != expected:
            case True:
                failures.append(f"_read_all({source!r}) expected {expected!r}, got {actual!r}")
    return failures
