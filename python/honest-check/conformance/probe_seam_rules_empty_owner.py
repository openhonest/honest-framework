# scenario: run_seam_rules passes empty evidence for invalid seams on the manifest owner
# inherits: hd=python/honest-check/honest-check.hd::run_seam_rules -> feature=specs/features/honest-check.feature::run_seam_rules passes empty evidence for invalid seams on the manifest owner
"""Invalid side-effect seams leave the manifest owner with uncovered dependencies."""

from itertools import compress

from honest_check.seams import run_seam_rules
from honest_design import read_hd

_PATHS = {
    "app": "packages/app/app.hd",
    "worker": "packages/app/worker.hd",
    "data": "packages/data/data.hd",
    "door": "packages/data/door.hd",
}
_OTHER_MODULES = (
    "module worker\n  fn work : () -> int\n",
    "module data\n  fn interior : () -> int\n",
    "module door\n  boundary_in fn open : () -> int\n",
)
_CASES = (
    ("data", ["HC-REF012"]),
    ("ghost.open", ["HC-REF012"]),
    ("data.missing", ["HC-REF006", "HC-REF012"]),
    ("data.interior", ["HC-REF007", "HC-REF012"]),
)


def probe_seam_rules_empty_owner() -> list[str]:
    """Require ordered seam and manifest findings at the app declaration."""
    failures = []
    for target, rule_ids in _CASES:
        app = f'module app\n  reader fn load : () -> int side_effect reads "{target}"\n'
        modules = [read_hd(source)["ok"]["modules"][0] for source in (app, *_OTHER_MODULES)]
        findings = run_seam_rules(
            declarations={module["name"]: module for module in modules},
            paths=_PATHS,
            manifest_deps={"app": ["data"]},
            in_scope=["app"],
        )
        actual = [
            (finding["rule_id"], finding["severity"], finding["source_location"])
            for finding in findings
        ]
        expected = [(rule_id, "error", _PATHS["app"]) for rule_id in rule_ids]
        failures.extend(compress(
            (f"{target}: expected {expected!r}, got {actual!r}",),
            (actual != expected,),
        ))
        coverage_findings = filter(lambda finding: finding["rule_id"] == "HC-REF012", findings)
        coverage_messages = (finding["message"] for finding in coverage_findings)
        required_terms = ("data", "resolved side-effect seam", "resolved pure_call")
        incomplete_messages = filter(
            lambda message: not all(term in message for term in required_terms),
            coverage_messages,
        )
        failures.extend(
            f"{target}: expected resolved coverage wording naming data, got {message!r}"
            for message in incomplete_messages
        )
    return failures
