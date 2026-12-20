# scenario: grammar_for_path
# inherits: hd=python/honest-check/honest-check.hd::grammar_for_path -> feature=specs/features/honest-check.feature::grammar_for_path
from itertools import compress

from honest_check.context import grammar_for_path

# language_of's unplaceable_extension fault surfaces as honest-parse's own err
# envelope, the wrapped shape {"err": {is_err, code, category, message, results,
# detail}}. grammar_for_path now returns that envelope unchanged for a suffix the
# table does not carry, instead of guessing "python".
_FAULT_CODE = "unplaceable_extension"
_FAULT_CATEGORY = "client"

_CASES = (
    # recognized suffixes return the grammar name as a plain str
    {"kind": "grammar", "given": {"path": "src/check.js"}, "expect": "javascript"},
    {"kind": "grammar", "given": {"path": "src/check.py"}, "expect": "python"},
    {"kind": "grammar", "given": {"path": "src/check.php"}, "expect": "php"},
    # a rejected neighbour of the accepted suffixes: unrecognized, extensionless
    # and the empty path each fail closed with the unplaceable_extension fault
    {"kind": "fault", "given": {"path": "src/check.unrecognized"}, "expect": "src/check.unrecognized"},
    {"kind": "fault", "given": {"path": "src/check"}, "expect": "src/check"},
    {"kind": "fault", "given": {"path": ""}, "expect": ""},
)


def _dig(value, *keys):
    for key in keys:
        if not isinstance(value, dict):
            return None
        value = value.get(key)
    return value


def _grammar_failures(path, expect, got):
    mismatch = got != expect
    message = (
        f"grammar_for_path({path!r}) returned {got!r}, expected {expect!r}"
    )
    return list(compress([message], [mismatch]))


def _fault_failures(path, expect, got):
    observed = {
        "is_err": _dig(got, "err", "is_err"),
        "category": _dig(got, "err", "category"),
        "code": _dig(got, "err", "code"),
        "detail.path": _dig(got, "err", "detail", "path"),
    }
    expected = {
        "is_err": True,
        "category": _FAULT_CATEGORY,
        "code": _FAULT_CODE,
        "detail.path": expect,
    }
    return [
        f"grammar_for_path({path!r}) {field}: got {observed[field]!r}, "
        f"expected {expected[field]!r} (got {got!r})"
        for field in expected
        if observed[field] != expected[field]
    ]


_CHECKS = {"grammar": _grammar_failures, "fault": _fault_failures}


def probe_grammar_for_path() -> list[str]:
    """A recognized suffix returns its grammar name, and an unrecognized,
    extensionless or empty path fails closed with language_of's
    unplaceable_extension fault rather than guessing python."""
    failures = []
    for case in _CASES:
        path = case["given"]["path"]
        got = grammar_for_path(**case["given"])
        failures.extend(_CHECKS[case["kind"]](path, case["expect"], got))
    return failures
