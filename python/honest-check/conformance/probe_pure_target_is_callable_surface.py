# scenario: pure_target_is_callable
# inherits: hd=python/honest-check/honest-check.hd::pure_target_is_callable -> feature=specs/features/honest-check.feature::pure_target_is_callable reads the module's publication surface and boundary -> test=python/honest-check/conformance/probe_pure_target_is_callable_surface.py::probe_pure_target_is_callable_surface
"""pure_target_is_callable decides publication by membership in the module's surface:
a pure target is published only when it is named by an entry target, an `exports` key,
or `__all__`. No module shape (boundaried or boundaryless) publishes a target the surface
does not name."""

# Case A — exports as a surface. The target `answer` is published ONLY because the
# module's `exports` key names it. Publication is surface membership, full stop; the
# presence of the boundary_in `door` neither helps nor hinders it. It must be callable.
_EXPORTS_ONLY = {
    'utils': {
        'name': 'utils',
        'functions': [
            {'name': 'answer', 'role': 'fn', 'side_effects': []},
            {'name': 'door', 'role': 'boundary_in', 'side_effects': []},
        ],
        'exports': ['answer'],
    },
}

# Case B — __all__ as a surface. The target `answer` is published ONLY because the
# module's `__all__` key names it (no exports, no entry). It must still be callable.
_ALL_ONLY = {
    'utils': {
        'name': 'utils',
        'functions': [
            {'name': 'answer', 'role': 'fn', 'side_effects': []},
            {'name': 'door', 'role': 'boundary_in', 'side_effects': []},
        ],
        '__all__': ['answer'],
    },
}

# Case C — an interior target named by no surface. The target `answer` is named by
# no entry, no export, no __all__: nothing in the module's surface reaches it, so it
# is unpublished and NOT callable. The `boundary_out` (`sink`) is irrelevant to that
# verdict; publication turns solely on surface membership, which `answer` lacks.
_BOUNDARY_OUT_INTERIOR = {
    'utils': {
        'name': 'utils',
        'functions': [
            {'name': 'answer', 'role': 'fn', 'side_effects': []},
            {'name': 'sink', 'role': 'boundary_out', 'side_effects': []},
        ],
    },
}

_CASES = [
    {'given': {'target': 'utils.answer', 'declarations': _EXPORTS_ONLY}, 'expect': True},
    {'given': {'target': 'utils.answer', 'declarations': _ALL_ONLY}, 'expect': True},
    {'given': {'target': 'utils.answer', 'declarations': _BOUNDARY_OUT_INTERIOR}, 'expect': False},
]


def probe_pure_target_is_callable_surface():
    """A pure target is published and callable exactly when it is a member of the
    module's surface (entry targets ∪ `exports` ∪ `__all__`), and unpublished otherwise."""
    try:
        from honest_check.seams import pure_target_is_callable
    except ImportError as exc:
        return [f"cannot import pure_target_is_callable: {exc}"]

    bad = []
    for case in _CASES:
        got = pure_target_is_callable(**case['given'])
        if got != case['expect']:
            bad.append(
                f"pure_target_is_callable({case['given']['target']!r}, ...) -> {got!r}, "
                f"expected {case['expect']!r}"
            )
    return bad
