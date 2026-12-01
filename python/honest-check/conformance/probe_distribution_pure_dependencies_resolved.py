# scenario: distribution_dependencies includes only resolved calls from the caller distribution
# inherits: hd=python/honest-check/honest-check.hd::distribution_dependencies -> feature=specs/features/honest-check.feature::distribution_dependencies includes only resolved calls from the caller distribution
"""Collect only successful pure-call evidence from the caller distribution."""


def _caller(name, targets):
    return {
        "name": name,
        "functions": [{"name": "read", "role": "fn", "side_effects": [], "pure_calls": targets}],
        "entries": [],
    }


def _target(name, role):
    return {
        "name": name,
        "functions": [{"name": "answer", "role": role, "side_effects": [], "pure_calls": []}],
        "entries": [{"target": "answer"}],
    }


def _resolution(target, status):
    return {"caller": "read", "target": target, "module": target.split(".")[0], "status": status}


def probe_distribution_pure_dependencies_resolved():
    """Compare exact covered sets for nested and root caller directories."""
    try:  # honest: ignore HC-P002: report an unavailable contract at the probe boundary
        from honest_check.seams import distribution_dependencies
    except ImportError as exc:
        return [f"cannot import distribution_dependencies: {exc}"]

    declarations = {
        "app": _caller("app", ["utils.answer"]),
        "worker": _caller("worker", ["math.answer", "missing.answer", "world.answer"]),
        "outsider": _caller("outsider", ["external.answer"]),
        "utils": _target("utils", "fn"),
        "math": _target("math", "fn"),
        "world": _target("world", "boundary_in"),
        "external": _target("external", "fn"),
    }
    paths = {
        "app": "packages/app/app.hd",
        "worker": "packages/app/worker.hd",
        "outsider": "packages/other/outsider.hd",
        "utils": "packages/utils/utils.hd",
        "math": "packages/math/math.hd",
        "world": "packages/world/world.hd",
        "external": "packages/external/external.hd",
    }
    calls = {
        "app": [_resolution("utils.answer", "resolved")],
        "worker": [
            _resolution("math.answer", "resolved"),
            _resolution("missing.answer", "unresolved"),
            _resolution("world.answer", "invalid_role"),
        ],
        "outsider": [_resolution("external.answer", "resolved")],
    }

    root_declarations = {
        **declarations,
        "worker": _caller("worker", [call["target"] for call in calls["worker"]] + ["utils.answer"]),
        "unplaced": _caller("unplaced", ["stray.answer"]),
        "stray": _target("stray", "fn"),
        "utils_manifest": _caller("utils_manifest", []),
    }
    root_paths = {
        **paths,
        "app": "app.hd",
        "worker": "worker.hd",
        "outsider": "other/outsider.hd",
        "unplaced": "",
        "stray": "packages/stray/stray.hd",
        "utils_manifest": "packages/utils/utils_manifest.hd",
    }
    root_calls = {
        **calls,
        "worker": [*calls["worker"], _resolution("utils.answer", "resolved")],
        "unplaced": [_resolution("stray.answer", "resolved")],
    }
    cases = (
        ("nested distribution", declarations, paths, calls, {"utils", "math"}),
        ("root distribution", root_declarations, root_paths, root_calls, {"utils", "utils_manifest", "math"}),
    )
    results = (
        (description, distribution_dependencies("app", loaded, registry, resolutions), expected)
        for description, loaded, registry, resolutions, expected in cases
    )
    return [
        f"{description}: distribution_dependencies returned {got!r}, expected {expected!r}"
        for description, got, expected in filter(lambda result: result[1] != result[2], results)
    ]
