# scenario: run_seam_rules uses an out-of-scope caller sibling and target sibling for coverage
# inherits: hd=python/honest-check/honest-check.hd::run_seam_rules -> feature=specs/features/honest-check.feature::run_seam_rules uses an out-of-scope caller sibling and target sibling for coverage
"""Gate evidence follows valid seams across known distribution ownership."""

_PATHS = {
    "app": "packages/app/app.hd",
    "worker": "packages/app/worker.hd",
    "data": "packages/data/data.hd",
    "door": "packages/data/door.hd",
}
_ROOTS = {"packages/app", "packages/data"}
_CASES = (
    ("worker", "door.open", _ROOTS, ["app"], []),
    ("worker", "door.open", {"packages/data"}, ["app"], [("HC-REF012", "app")]),
    ("worker", "door.open", {"packages/app"}, ["app"], [("HC-REF012", "app")]),
    ("worker", "door.missing", _ROOTS, [], [("HC-REF012", "app"), ("HC-REF006", "worker"), ("HC-REF010", "data")]),
    ("app", "data", _ROOTS, ["app"], [("HC-REF012", "app"), ("HC-REF008", "app")]),
    ("app", "ghost.open", _ROOTS, ["app"], [("HC-REF012", "app")]),
    ("app", "data.missing", _ROOTS, ["app"], [("HC-REF006", "app"), ("HC-REF012", "app")]),
    ("app", "data.interior", _ROOTS, ["app"], [("HC-REF007", "app"), ("HC-REF012", "app")]),
)


def probe_run_seam_rules_resolved_seam_evidence():
    from honest_check import check_seams
    from honest_design import read_hd

    failures = []
    for caller, target, roots, scope, expected in _CASES:
        sources = {
            "app": "module app\n",
            "worker": "module worker\n",
            "data": "module data\n  fn interior : () -> int\n",
            "door": 'module door\n  boundary_in fn open : () -> int side_effect reads "file"\n',
        }
        sources[caller] += f'  reader fn load : () -> int side_effect reads "{target}"\n'
        declarations = {name: read_hd(source)["ok"]["modules"][0] for name, source in sources.items()}
        findings = check_seams(declarations, _PATHS, {"app": ["data"]}, roots, scope)
        got = [(finding["rule_id"], finding["source_location"]) for finding in findings]
        for finding in findings:
            if finding["rule_id"] == "HC-REF012" and "which has no resolved side-effect seam or resolved pure_call" not in finding["message"]:
                failures.append(f"{caller} -> {target}: absent resolved seam explanation: {finding!r}")
        want = [(rule, _PATHS[owner]) for rule, owner in expected]
        if got != want:
            failures.append(f"{caller} -> {target}, roots={sorted(roots)}, scope={scope}: got {got}, expected {want}")
    return failures
