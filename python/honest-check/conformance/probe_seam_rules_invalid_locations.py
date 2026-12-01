# scenario: run_seam_rules reports missing coverage at the owner and invalid landings at their callers
# inherits: hd=python/honest-check/honest-check.hd::run_seam_rules -> feature=specs/features/honest-check.feature::run_seam_rules reports missing coverage at the owner and invalid landings at their callers
"""Check the order and declaration paths of missing coverage and invalid landings."""


def probe_seam_rules_invalid_locations() -> list[str]:
    """Require the exact findings for owner-only, caller-only, and workspace scope."""
    from honest_check import seams
    from honest_design import read_hd

    run_seam_rules = vars(seams).get("run_seam_rules")
    match run_seam_rules:
        case None:
            return ["cannot import name 'run_seam_rules' from 'honest_check.seams'"]

    sources = (
        "module app\n  fn start : () -> int\n",
        'module worker\n  reader fn load : () -> int side_effect reads "door.missing"'
        ' side_effect reads "door.interior"\n',
        "module data\n  fn value : () -> int\n",
        'module door\n  boundary_in fn open : () -> int side_effect reads "file:data"\n'
        "  fn interior : () -> int\n",
    )
    paths = {
        "app": "packages/app/app.hd",
        "worker": "packages/app/worker.hd",
        "data": "packages/data/data.hd",
        "door": "packages/data/door.hd",
    }
    owner = [("HC-REF012", "error", paths["app"], ("data",))]
    worker = [
        ("HC-REF006", "error", paths["worker"], ("load", "door.missing")),
        ("HC-REF007", "error", paths["worker"], ("load", "door.interior")),
    ]
    failures = []
    for scope, expected in [(["app"], owner), (["worker"], worker), ([], owner + worker)]:
        modules = [read_hd(source)["ok"]["modules"][0] for source in sources]
        findings = run_seam_rules(
            declarations={module["name"]: module for module in modules},
            paths=paths.copy(),
            manifest_deps={"app": ["data"]},
            in_scope=scope,
        )
        triples = [(d["rule_id"], d["severity"], d["source_location"]) for d in findings]
        expected_triples = [(rule, severity, path) for rule, severity, path, _ in expected]
        match triples == expected_triples:
            case False:
                failures.append(f"in_scope={scope!r}: expected {expected_triples!r}, got {triples!r}")
                continue
        for finding, (rule, _, _, names) in zip(findings, expected, strict=True):
            message = finding["message"]
            match all(name in message for name in names):
                case False:
                    failures.append(
                        f"in_scope={scope!r}: {rule} message must name {names!r}, got {message!r}"
                    )
    return failures
