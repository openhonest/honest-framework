# scenario: run_seam_rules accepts a resolved pure call as dependency evidence
# inherits: hd=python/honest-check/honest-check.hd::run_seam_rules -> feature=specs/features/honest-check.feature::run_seam_rules accepts a resolved pure call as dependency evidence -> test=python/honest-check/conformance/probe_check_ref012_pure_call_satisfies.py::probe_check_ref012_pure_call_satisfies
"""A resolved pure call covers the manifest dependency without an I/O seam."""

_APP = (
    "module app\n"
    '  fn read : () -> int pure_call "utils.answer" note "uses the pure answer"\n'
)
_BARE = (
    "module bare\n"
    '  fn run : () -> int note "touches utils only through the manifest"\n'
)
_UTILS = (
    "module utils\n"
    '  fn answer : () -> int note "returns one"\n'
    '  entry "import utils" -> answer\n'
)


def probe_check_ref012_pure_call_satisfies():
    """Require no findings for the resolved call and one for the bare dependency."""
    try:
        from honest_check.seams import run_seam_rules
    except ImportError as exc:
        return [f"cannot import run_seam_rules: {exc}"]
    try:
        from honest_design import read_hd
    except ImportError as exc:
        return [f"cannot import honest_design.read_hd: {exc}"]

    app = read_hd(_APP)["ok"]["modules"][0]
    bare = read_hd(_BARE)["ok"]["modules"][0]
    utils = read_hd(_UTILS)["ok"]["modules"][0]

    bad = []
    resolved = run_seam_rules(
        declarations={"app": app, "utils": utils},
        paths={"app": "packages/app/app.hd", "utils": "packages/utils/utils.hd"},
        manifest_deps={"app": ["utils"]},
        in_scope=["app"],
    )
    if resolved != []:
        bad.append(f"resolved pure call: expected [], got {resolved!r}")

    bare_path = "packages/bare/bare.hd"
    bare_findings = run_seam_rules(
        declarations={"bare": bare, "utils": utils},
        paths={"bare": bare_path, "utils": "packages/utils/utils.hd"},
        manifest_deps={"bare": ["utils"]},
        in_scope=["bare"],
    )
    bare_summary = [
        (
            finding["rule_id"],
            finding["severity"],
            finding["source_location"],
            "utils" in finding["message"],
        )
        for finding in bare_findings
    ]
    if bare_summary != [("HC-REF012", "error", bare_path, True)]:
        bad.append(
            f"bare dependency: expected one HC-REF012 error naming utils at {bare_path}, "
            f"got {bare_findings!r}"
        )
    return bad


if __name__ == "__main__":
    failures = probe_check_ref012_pure_call_satisfies()
    if failures:
        for line in failures:
            print("FAIL:", line)
        raise SystemExit(1)
    print("probe_check_ref012_pure_call_satisfies: PASS")
