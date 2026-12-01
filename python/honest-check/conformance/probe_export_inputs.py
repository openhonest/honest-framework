# scenario: export_inputs pairs independently prepared initializer contexts
# inherits: hd=python/honest-check/honest-check.hd::export_inputs -> feature=specs/features/honest-check.feature::export_inputs pairs independently prepared initializer contexts
"""Verify that each prepared initializer context stays in its declared slot."""

from itertools import compress

from honest_check import build_context
from honest_check.crossing import export_inputs


def probe_export_inputs() -> list[str]:
    """Check the prepared contexts, independent diagnostic location, and absent inputs."""
    original_source: bytes = b'class ReadError(Exception):\r\n    pass\r\n__all__ = ["ReadError"]\r\n'
    normalized_source: bytes = b'class ReadError(Exception):\n    pass\n__all__ = ["ReadError"]\n'
    rule_config: dict[str, dict[str, int]] = {}
    original = build_context(original_source, "pkg/__init__.py", rule_config)
    normalized = build_context(normalized_source, "exports.py", rule_config)
    invalid = build_context(b'__all__ = ["Ghost", 1]\n', "exports.py", rule_config)
    fixtures_ready = "root" in original and "root" in normalized and "root" in invalid

    cases = [
        {
            "label": "both contexts prepared",
            "given": (original, normalized, None),
            "expect": {"original": original, "normalized": normalized, "invalid_list_location": None},
        },
        {
            "label": "no binding verification",
            "given": (None, normalized, None),
            "expect": {"original": None, "normalized": normalized, "invalid_list_location": None},
        },
        {
            "label": "invalid list without binding verification",
            "given": (None, invalid, "pkg/__init__.py"),
            "expect": {"original": None, "normalized": invalid, "invalid_list_location": "pkg/__init__.py"},
        },
        {
            "label": "no initializer",
            "given": (None, None, None),
            "expect": {"original": None, "normalized": None, "invalid_list_location": None},
        },
    ]
    failures = list(compress(
        ["export_inputs fixtures did not produce all three CheckContext records"],
        [not fixtures_ready],
    ))
    for case in compress(cases, [fixtures_ready] * len(cases)):
        actual = export_inputs(*case["given"])
        failures.extend(compress(
            [f"export_inputs ({case['label']}): expected the declared initializer slots"],
            [actual != case["expect"]],
        ))
    return failures
