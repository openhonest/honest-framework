# scenario: _ref012_one returns no diagnostic for an external dependency
# inherits: hd=python/honest-check/honest-check.hd::_ref012_one -> feature=specs/features/honest-check.feature::_ref012_one returns no diagnostic for an external dependency -> test=python/honest-check/conformance/probe_ref012_external.py::probe_ref012_external
"""Verify the empty diagnostic list for the external dependency fixture."""


from itertools import compress


def probe_ref012_external() -> list[str]:
    """Call the five-argument rule and require exactly an empty list."""
    from honest_check.seams import _ref012_one

    try:  # honest: ignore HC-P002: report the legacy signature failure at the probe boundary
        actual = _ref012_one(
            "external", set(), ["data"], "packages/app/app.hd", "Add coupling evidence."
        )
    except TypeError as exc:
        return [f"_ref012_one call failed: {exc}"]

    matches = type(actual) is list and actual == []  # honest: ignore HC-P005: assert the observable return type
    failure = f"_ref012_one for external dependency returned {actual!r}, expected []"
    return list(compress([failure], [not matches]))
