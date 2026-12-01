# scenario: distribution_dependencies excludes targets with unknown registered paths
# inherits: hd=python/honest-check/honest-check.hd::distribution_dependencies -> feature=specs/features/honest-check.feature::distribution_dependencies excludes targets with unknown registered paths
"""Require registered paths to credit the seam target and its siblings."""


def probe_dependency_target_no_path():
    """Compare exact covered sets for six cases with missing or empty target paths."""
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
    caller_paths = {"app": "packages/app/app.hd", "worker": "packages/app/worker.hd"}
    data_path = "packages/data/data.hd"
    door_path = "packages/data/door.hd"
    cases = (
        ("door omitted", {"data": data_path}, set()),
        ("door empty", {"data": data_path, "door": ""}, set()),
        ("data omitted", {"door": door_path}, {"door"}),
        ("data empty", {"data": "", "door": door_path}, {"door"}),
        ("both omitted", {}, set()),
        ("both empty", {"data": "", "door": ""}, set()),
    )
    results = (
        (label, distribution_dependencies("app", declarations, {**caller_paths, **targets}, {}), expected)
        for label, targets, expected in cases
    )
    return [
        f"{label}: distribution_dependencies returned {sorted(actual)!r}, expected {sorted(expected)!r}"
        for label, actual, expected in filter(lambda result: result[1] != result[2], results)
    ]
