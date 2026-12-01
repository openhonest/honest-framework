# scenario: run_seam_rules uses an out-of-scope caller sibling and target sibling for coverage
# inherits: hd=python/honest-check/honest-check.hd::run_seam_rules -> feature=specs/features/honest-check.feature::run_seam_rules uses an out-of-scope caller sibling and target sibling for coverage
"""Credit a scoped manifest dependency through a seam between two siblings."""

_DECLARATIONS = (
    "module app\n  layer correctness\n",
    'module worker\n  layer correctness\n'
    '  reader fn load : () -> int side_effect reads "door.open" note "Loads data."\n',
    "module data\n  layer correctness\n",
    'module door\n  layer correctness\n'
    '  boundary_in fn open : () -> int side_effect reads "file:data" note "Opens data."\n',
)


def probe_seam_rules_sibling_coverage() -> list[str]:
    """The worker seam covers app's dependency on data while only app is in scope."""
    from honest_check.seams import run_seam_rules
    from honest_design import read_hd

    modules = [read_hd(source)["ok"]["modules"][0] for source in _DECLARATIONS]
    findings = run_seam_rules(
        declarations={module["name"]: module for module in modules},
        paths={
            "app": "packages/app/app.hd",
            "worker": "packages/app/worker.hd",
            "data": "packages/data/data.hd",
            "door": "packages/data/door.hd",
        },
        manifest_deps={"app": ["data"]},
        in_scope=["app"],
    )
    match findings:
        case []:
            return []
        case _:
            return [
                "Expected [] for app's dependency on data covered by worker.load via door.open, "
                f"got {findings!r}"
            ]
