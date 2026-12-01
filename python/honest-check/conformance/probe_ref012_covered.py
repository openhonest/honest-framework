# scenario: _ref012_one returns no diagnostic for a covered workspace dependency
# inherits: hd=python/honest-check/honest-check.hd::_ref012_one -> feature=specs/features/honest-check.feature::_ref012_one returns no diagnostic for a covered workspace dependency
"""Require an empty diagnostic list for the covered workspace dependency.

P21 evidence from fresh processes running this callable:
- Checkout baseline (exit 1): call failed with TypeError,
  "_ref012_one() got an unexpected keyword argument 'covered_names'".
- Isolated reference (exit 0): five required parameters, external or covered
  dependencies return [], and uncovered workspace dependencies emit HC-REF012.
  This probe returned [].
- Ignore coverage (exit 1): expected an empty list, got
  [{'rule_id': 'HC-REF012', 'severity': 'error',
    'message': 'data: Add coupling evidence.',
    'source_location': 'packages/app/app.hd', 'context': '', 'fixable': False}] (list).
- Return None (exit 1): expected an empty list, got None (NoneType).
- Return an empty tuple (exit 1): expected an empty list, got () (tuple).
- Return an empty dict (exit 1): expected an empty list, got {} (dict).

The scenario observes an empty built-in list. An always-empty-list implementation
requires the separate uncovered-dependency scenario to distinguish it.
"""

from honest_check.seams import _ref012_one


def probe_ref012_covered() -> list[str]:
    """Call the five-argument helper with the exact covered fixture."""
    try:  # honest: ignore HC-P002: report a call failure at the probe boundary
        actual = _ref012_one(
            dependency="data",
            covered_names={"data"},
            workspace=["data"],
            path="packages/app/app.hd",
            missing_coverage_message="Add coupling evidence.",
        )
    except TypeError as exc:
        return [f"covered workspace dependency: call failed: {exc}"]
    actual_type = type(actual)  # honest: ignore HC-P005: assert the exact output type
    match (actual_type is list, actual):
        case (True, []):
            return []
    return [
        f"covered workspace dependency: expected an empty list, "
        f"got {actual!r} ({actual_type.__name__})"
    ]
