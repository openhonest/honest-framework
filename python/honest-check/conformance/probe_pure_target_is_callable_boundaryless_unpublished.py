# scenario: pure_target_is_callable returns false for a boundaryless module function with no entry or export
# inherits: hd=python/honest-check/honest-check.hd::pure_target_is_callable -> feature=specs/features/honest-check.feature::pure_target_is_callable returns false for a boundaryless module function with no entry or export -> test=python/honest-check/conformance/probe_pure_target_is_callable_boundaryless_unpublished.py::probe_pure_target_is_callable_boundaryless_unpublished
"""Declaring no boundary does not publish a module's whole surface: a boundaryless
library still holds interior helpers an outside module must not reach. A plain pure
fn in a boundaryless library is callable only when an explicit entry or export reaches
it, so a boundaryless fn with no entry and no export is interior and refused — false."""

# utils declares NO boundary (no boundary_in, no boundary_out), names `helper` as a
# plain fn with no side effects, and has NO entry and NO export reaching it. Declaring
# no boundary does not publish helper; it stays interior, so the predicate returns false.
_UTILS = (
    "module utils\n"
    '  fn helper : () -> int note "an interior function no entry or export reaches"\n'
)

_CASES = [
    {"target": "utils.helper", "expect": False},  # boundaryless, no entry/export -> interior -> false
]


def probe_pure_target_is_callable_boundaryless_unpublished():
    """A boundaryless library's plain pure fn, reached by no entry and no export, is
    interior and not a callable pure target: the predicate returns false."""
    try:
        from honest_check.seams import pure_target_is_callable
    except ImportError as exc:
        return [f"cannot import pure_target_is_callable: {exc}"]
    from honest_design import read_hd

    utils = read_hd(_UTILS)["ok"]["modules"][0]
    declarations = {utils["name"]: utils}

    bad = []
    for case in _CASES:
        got = pure_target_is_callable(case["target"], declarations)
        if got != case["expect"]:
            bad.append(
                f"pure_target_is_callable({case['target']!r}, declarations) -> "
                f"{got!r}, expected {case['expect']!r}"
            )
    return bad
