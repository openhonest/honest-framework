# scenario: _exported_names returns an empty set when export source is omitted
# inherits: hd=python/honest-check/honest-check.hd::_exported_names -> feature=specs/features/honest-check.feature::_exported_names returns an empty set when export source is omitted
"""Verify that _exported_names returns an empty set when export source is omitted."""


def probe__exported_names_omitted():
    """Check omission and the supplied literal export list."""
    from honest_check import NOTHING, build_context
    from honest_check.crossing import _exported_names

    cases = [
        ("omitted", NOTHING, set()),
        ("supplied", build_context(b'__all__ = ["read"]\n', "exports.py", {}), {"read"}),
    ]
    results = [
        (label, _exported_names(export_context), expected)
        for label, export_context, expected in cases
    ]
    mismatches = filter(lambda result: result[1] != result[2], results)
    return [
        f"_exported_names({label}) returned {actual!r}, expected {expected!r}"
        for label, actual, expected in mismatches
    ]
