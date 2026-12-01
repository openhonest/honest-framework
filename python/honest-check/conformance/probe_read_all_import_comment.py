# scenario: _read_all keeps a literal list when an import comment mentions its name
# inherits: hd=python/honest-check/honest-check.hd::_read_all -> feature=specs/features/honest-check.feature::_read_all keeps a literal list when an import comment mentions its name

from honest_check import build_context
from honest_check.crossing import _read_all, empty_rule_config


def probe_read_all_import_comment() -> list[str]:
    """_read_all keeps a literal list when an import comment mentions its name."""
    cases = [
        (b'__all__ = ["read"]\nfrom names import (\n    # __all__\n    other,\n)\n', {"read"}),
    ]
    failures = []
    for source, expected in cases:
        context = build_context(source, "exports.py", empty_rule_config())
        actual = _read_all(context)
        match actual != expected:
            case True:
                failures.append(f"_read_all({source!r}) expected {sorted(expected)!r}, got {actual!r}")
    return failures
