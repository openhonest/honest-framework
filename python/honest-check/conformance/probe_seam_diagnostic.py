# scenario: _seam_diagnostic preserves the supplied rule path and message
# inherits: hd=python/honest-check/honest-check.hd::_seam_diagnostic -> feature=specs/features/honest-check.feature::_seam_diagnostic preserves the supplied rule path and message
"""Require the exact six-field error diagnostic for the supplied seam."""

def probe_seam_diagnostic() -> list[str]:
    """Compare the complete diagnostic with the scenario's expected record."""
    from honest_check.seams import _seam_diagnostic

    rule_id = "HC-REF007"
    path = "packages/app/worker.hd"
    message = "worker.load calls data.interior."
    expected = {
        "rule_id": rule_id,
        "severity": "error",
        "source_location": path,
        "message": message,
        "context": "",
        "fixable": False,
    }
    actual = _seam_diagnostic(rule_id, path, message)
    match actual == expected and actual["fixable"] is False:
        case True:
            return []
        case False:
            return [f"_seam_diagnostic: expected {expected!r}, got {actual!r}"]
