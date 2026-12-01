# scenario: distribution_dependencies excludes callers with unknown registered paths
# inherits: hd=python/honest-check/honest-check.hd::distribution_dependencies -> feature=specs/features/honest-check.feature::distribution_dependencies excludes callers with unknown registered paths
"""Require both caller paths before crediting the worker's seam."""


def probe_dependency_caller_no_path():
    """Compare exact covered sets for six unknown-path cases and a registered control."""
    try:  # honest: ignore HC-P002: report an unavailable contract at the probe boundary
        from honest_check.seams import distribution_dependencies
    except ImportError as exc:
        return [f"cannot import distribution_dependencies: {exc}"]

    from honest_design import read_hd

    sources = (
        "module app\n",
        'module worker\n\n  fn load : () -> any side_effect reads "door.open"\n',
        "module data\n",
        "module door\n\n  boundary_in fn open : () -> any\n",
    )
    declarations = {
        module["name"]: module
        for source in sources
        for module in read_hd(source)["ok"]["modules"]
    }
    target_paths = {"data": "packages/data/data.hd", "door": "packages/data/door.hd"}
    app_path = "packages/app/app.hd"
    worker_path = "packages/app/worker.hd"
    cases = (
        ("app omitted", {"worker": worker_path}, set()),
        ("app empty", {"app": "", "worker": worker_path}, set()),
        ("worker omitted", {"app": app_path}, set()),
        ("worker empty", {"app": app_path, "worker": ""}, set()),
        ("both omitted", {}, set()),
        ("both empty", {"app": "", "worker": ""}, set()),
        ("both registered", {"app": app_path, "worker": worker_path}, {"data", "door"}),
    )
    results = (
        (label, distribution_dependencies("app", declarations, {**target_paths, **callers}, {}), expected)
        for label, callers, expected in cases
    )
    return [
        f"{label}: distribution_dependencies returned {sorted(actual)!r}, expected {sorted(expected)!r}"
        for label, actual, expected in filter(lambda result: result[1] != result[2], results)
    ]
