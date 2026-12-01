# scenario: check_ref012 uses only supplied resolved names in manifest order
# inherits: hd=python/honest-check/honest-check.hd::check_ref012 -> feature=specs/features/honest-check.feature::check_ref012 uses only supplied resolved names in manifest order
"""Check the ordered manifest findings for supplied resolved dependencies."""


def probe_resolved_ref012_order() -> list[str]:
    """Require exactly the two uncovered workspace dependencies in manifest order."""
    from honest_check import check_ref012

    manifest_deps = ["missing_b", "external", "covered", "missing_a"]
    path = "packages/app/app.hd"
    findings = check_ref012(
        {"covered"}, manifest_deps, ["covered", "missing_a", "missing_b"], path
    )
    actual = [
        (
            finding["rule_id"],
            finding["severity"],
            finding["source_location"],
            list(filter(lambda name: name in finding["message"], manifest_deps)),
            "resolved side-effect seam" in finding["message"],
            "resolved pure_call" in finding["message"],
            finding["context"],
            finding["fixable"],
        )
        for finding in findings
    ]
    expected = [
        ("HC-REF012", "error", path, ["missing_b"], True, True, "", False),
        ("HC-REF012", "error", path, ["missing_a"], True, True, "", False),
    ]
    match actual == expected:
        case True:
            return []
        case False:
            return [f"check_ref012 resolved findings: got {actual!r}, expected {expected!r}"]
