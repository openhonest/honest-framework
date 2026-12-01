# scenario: distribution_dependencies resolves the exact authored seam target before crediting siblings
# inherits: hd=python/honest-check/honest-check.hd::distribution_dependencies -> feature=specs/features/honest-check.feature::distribution_dependencies resolves the exact authored seam target before crediting siblings
"""Credit a target distribution only after resolving the authored boundary."""

_PATHS = {
    "app": "packages/app/app.hd",
    "worker": "packages/app/worker.hd",
    "data": "packages/data/data.hd",
    "door": "packages/data/door.hd",
}
_CASES = (
    ("missing function", "door.missing", "boundary_in ", ("open", "missing"), set()),
    ("missing module", "ghost.open", "boundary_in ", ("open",), set()),
    ("bare module", "door", "boundary_in ", ("open",), set()),
    ("plain function", "door.open", "", ("open",), set()),
    ("exact boundary", "door.open", "boundary_in ", ("open",), {"data", "door"}),
)


def probe_dependency_exact_target() -> list[str]:
    """Reject invalid landings and credit both siblings for the exact boundary."""
    try:  # honest: ignore HC-P002: report an unavailable contract at the probe boundary
        from honest_check.seams import distribution_dependencies
    except ImportError as exc:
        return [f"cannot import distribution_dependencies: {exc}"]

    from honest_design import read_hd

    results = []
    for label, target, role, sibling_doors, expected in _CASES:
        sources = (
            "module app\n  layer correctness\n",
            "module worker\n  layer correctness\n"
            f'  reader fn load : () -> int side_effect reads "{target}" note "Loads data."\n',
            "module data\n  layer correctness\n" + "".join(
                f'  boundary_in fn {name} : () -> int side_effect reads "file:data" note "Opens data."\n'
                for name in sibling_doors
            ),
            "module door\n  layer correctness\n"
            f'  {role}fn open : () -> int note "Opens data."\n',
        )
        modules = [read_hd(source)["ok"]["modules"][0] for source in sources]
        declarations = {module["name"]: module for module in modules}
        actual = distribution_dependencies("app", declarations, _PATHS, {})
        results.append((label, actual, expected))
    return [
        f"{label}: distribution_dependencies returned {sorted(actual)!r}, expected {sorted(expected)!r}"
        for label, actual, expected in filter(lambda result: result[1] != result[2], results)
    ]
