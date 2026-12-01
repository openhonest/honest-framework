# scenario: distribution_dependencies credits a target sibling through a published pure call
# inherits: hd=python/honest-check/honest-check.hd::distribution_dependencies -> feature=specs/features/honest-check.feature::distribution_dependencies credits a target sibling through a published pure call
"""Credit the target distribution only when the exact pure call resolves."""

_PATHS = {
    "app": "packages/app/app.hd",
    "worker": "packages/app/worker.hd",
    "data": "packages/data/data.hd",
    "door": "packages/data/door.hd",
}
_APP = "module app\n  layer correctness\n"
_WORKER = (
    "module worker\n  layer correctness\n"
    '  fn read : () -> int pure_call "door.answer" note "Reads the answer."\n'
)
_DATA = "module data\n  layer correctness\n"
_DOOR = "module door\n  layer correctness\n"
_ANSWER = '  fn answer : () -> int note "Returns the answer."\n'
_PUBLISHED = '  entry "import answer" -> answer\n'
_CASES = (
    ("published pure function", _DOOR + _ANSWER + _PUBLISHED, _DATA, {"data", "door"}),
    ("unpublished function", _DOOR + _ANSWER, _DATA, set()),
    (
        "side-effecting function",
        _DOOR
        + '  fn answer : () -> int side_effect reads "file:data" note "Reads the answer."\n'
        + _PUBLISHED,
        _DATA,
        set(),
    ),
    (
        "boundary",
        _DOOR + '  boundary_in fn answer : () -> int note "Returns the answer."\n' + _PUBLISHED,
        _DATA,
        set(),
    ),
    ("missing exact target", _DOOR, _DATA + _ANSWER + _PUBLISHED, set()),
)


def probe_dependency_pure_sibling() -> list[str]:
    """Compare exact coverage for the published pure call and four failed landings."""
    try:  # honest: ignore HC-P002: report an unavailable contract at the probe boundary
        from honest_check.seams import distribution_dependencies, resolve_pure_calls
    except ImportError as exc:
        return [f"cannot import distribution_dependencies: {exc}"]

    from honest_design import read_hd

    results = []
    for label, door, data, expected in _CASES:
        modules = [read_hd(source)["ok"]["modules"][0] for source in (_APP, _WORKER, data, door)]
        declarations = {module["name"]: module for module in modules}
        calls = {name: resolve_pure_calls(module, declarations) for name, module in declarations.items()}
        actual = distribution_dependencies("app", declarations, _PATHS, calls)
        results.append((label, actual, expected))
    return [
        f"{label}: distribution_dependencies returned {sorted(actual)!r}, "
        f"expected {sorted(expected)!r}"
        for label, actual, expected in filter(lambda result: result[1] != result[2], results)
    ]
