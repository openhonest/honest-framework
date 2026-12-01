# scenario: distribution_dependencies credits a caller in the exact registered parent folder
# inherits: hd=python/honest-check/honest-check.hd::distribution_dependencies -> feature=specs/features/honest-check.feature::distribution_dependencies credits a caller in the exact registered parent folder
"""Credit a worker's seam only when its registered parent matches app's."""

_DECLARATIONS = (
    "module app\n  layer correctness\n",
    'module worker\n  layer correctness\n'
    '  reader fn load : () -> int side_effect reads "door.open" note "Loads data."\n',
    "module data\n  layer correctness\n",
    'module door\n  layer correctness\n'
    '  boundary_in fn open : () -> int side_effect reads "file:data" note "Opens data."\n',
)


def probe_dependency_caller_folder() -> list[str]:
    """Check the exact covered set for each independent worker registration."""
    try:  # honest: ignore HC-P002: report a missing contract at the probe boundary
        from honest_check.seams import distribution_dependencies
    except ImportError as exc:
        return [f"cannot import distribution_dependencies: {exc}"]

    from honest_design import read_hd

    modules = [read_hd(source)["ok"]["modules"][0] for source in _DECLARATIONS]
    declarations = {module["name"]: module for module in modules}
    paths = {
        "app": "packages/app/app.hd",
        "data": "packages/data/data.hd",
        "door": "packages/data/door.hd",
    }
    cases = (
        ("packages/app/worker.hd", {"data", "door"}),
        ("packages/app/nested/worker.hd", set()),
        ("elsewhere/app/worker.hd", set()),
    )
    results = (
        (
            worker_path,
            distribution_dependencies(
                module_name="app",
                declarations=declarations,
                paths={**paths, "worker": worker_path},
                calls_by_module={},
            ),
            expected,
        )
        for worker_path, expected in cases
    )
    return [
        f"{worker_path}: distribution_dependencies returned {actual!r}, expected {expected!r}"
        for worker_path, actual, expected in filter(lambda row: row[1] != row[2], results)
    ]
