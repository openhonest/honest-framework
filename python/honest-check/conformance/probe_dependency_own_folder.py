# scenario: distribution_dependencies excludes resolved couplings within the caller folder
# inherits: hd=python/honest-check/honest-check.hd::distribution_dependencies -> feature=specs/features/honest-check.feature::distribution_dependencies excludes resolved couplings within the caller folder
"""Credit a resolved coupling only when it reaches a different distribution."""

_DECLARATIONS = (
    "module app\n  layer correctness\n",
    'module worker\n  layer correctness\n'
    '  reader fn load : () -> int side_effect reads "door.open" note "Loads data."\n',
    "module data\n  layer correctness\n",
    'module door\n  layer correctness\n'
    '  boundary_in fn open : () -> int side_effect reads "file:data" note "Opens data."\n',
)


def probe_dependency_own_folder() -> list[str]:
    """Moving door and data into app's folder removes all distribution credit."""
    try:  # honest: ignore HC-P002: report a missing contract at the probe boundary
        from honest_check.seams import distribution_dependencies
    except ImportError as exc:
        return [f"cannot import distribution_dependencies: {exc}"]

    from honest_design import read_hd

    modules = [read_hd(source)["ok"]["modules"][0] for source in _DECLARATIONS]
    declarations = {module["name"]: module for module in modules}
    paths = {
        "app": "packages/app/app.hd",
        "worker": "packages/app/worker.hd",
        "data": "packages/data/data.hd",
        "door": "packages/data/door.hd",
    }
    cases = (
        ("external folder", paths, {"data", "door"}),
        (
            "caller folder",
            {**paths, "data": "packages/app/data.hd", "door": "packages/app/door.hd"},
            set(),
        ),
    )
    results = (
        (label, distribution_dependencies("app", declarations, registry, {}), expected)
        for label, registry, expected in cases
    )
    return [
        f"{label}: distribution_dependencies returned {sorted(got)!r}, expected {sorted(expected)!r}"
        for label, got, expected in filter(lambda row: row[1] != row[2], results)
    ]
