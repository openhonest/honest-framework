# scenario: distribution_dependencies excludes unloaded names from folder membership
# inherits: hd=python/honest-check/honest-check.hd::distribution_dependencies -> feature=specs/features/honest-check.feature::distribution_dependencies excludes unloaded names from folder membership
"""Exclude a path-only name while crediting the loaded target and its sibling."""

_DECLARATIONS = (
    "module app\n  layer correctness\n",
    'module worker\n  layer correctness\n'
    '  reader fn load : () -> int side_effect reads "door.open" note "Loads data."\n',
    "module data\n  layer correctness\n",
    'module door\n  layer correctness\n'
    '  boundary_in fn open : () -> int side_effect reads "file:data" note "Opens data."\n',
)


def probe_dependency_unloaded_names() -> list[str]:
    """Credit data and door while excluding ghost from the same registered folder."""
    try:  # honest: ignore HC-P002: report an unavailable contract at the probe boundary
        from honest_check.seams import distribution_dependencies
    except ImportError as exc:
        return [f"cannot import distribution_dependencies: {exc}"]

    from honest_design import read_hd

    declarations = {
        module["name"]: module
        for source in _DECLARATIONS
        for module in read_hd(source)["ok"]["modules"]
    }
    cases = (
        (
            "unloaded ghost",
            {
                "module_name": "app",
                "declarations": declarations,
                "paths": {
                    "app": "packages/app/app.hd",
                    "worker": "packages/app/worker.hd",
                    "data": "packages/data/data.hd",
                    "door": "packages/data/door.hd",
                    "ghost": "packages/data/ghost.hd",
                },
                "calls_by_module": {},
            },
            {"data", "door"},
        ),
    )
    results = (
        (label, distribution_dependencies(**given), expected)
        for label, given, expected in cases
    )
    return [
        f"{label}: distribution_dependencies returned {sorted(actual)!r}, "
        f"expected {sorted(expected)!r}"
        for label, actual, expected in filter(lambda result: result[1] != result[2], results)
    ]
