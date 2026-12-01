# scenario: run_seam_rules confines a pure internal entry to its named sibling
# inherits: hd=python/honest-check/honest-check.hd::run_seam_rules -> feature=specs/features/honest-check.feature::run_seam_rules confines a pure internal entry to its named sibling
"""An internal grant requires both the named caller and shared ownership."""

from honest_check.seams import run_seam_rules
from honest_design import read_hd


def probe_run_seam_rules_internal_entry():
    target = (
        'module target\n  fn answer : () -> int note "returns one"\n'
        '  entry "internal sibling" -> answer\n'
    )
    source = (
        'module {}\n  fn ask : () -> int pure_call "target.answer" note "asks for an answer"\n'
    )
    sources = [target, *(source.format(caller) for caller in ("sibling", "bystander"))]
    modules = [read_hd(declaration)["ok"]["modules"][0] for declaration in sources]
    declarations = {module["name"]: module for module in modules}
    cases = (
        ("sibling", "packages/target/sibling.hd", "packages/target/target.hd", []),
        ("bystander", "packages/target/bystander.hd", "packages/target/target.hd", ["HC-REF007"]),
        ("sibling", "packages/other/sibling.hd", "packages/target/target.hd", ["HC-REF007"]),
        ("sibling", "", "packages/target/target.hd", ["HC-REF007"]),
        ("sibling", "packages/target/sibling.hd", "", ["HC-REF007"]),
        ("sibling", "packages/target/target.hd", "packages/target/target.hd", []),
    )
    failures = []
    for caller, caller_path, target_path, expected in cases:
        paths = {caller: caller_path, "target": target_path}
        findings = run_seam_rules(declarations, paths, {}, [caller])
        observed = [finding["rule_id"] for finding in findings]
        if observed != expected:
            failures.append(f"{caller} at {caller_path!r}, target at {target_path!r}: {observed!r} != {expected!r}")
    return failures
