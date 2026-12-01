# scenario: check_ref012 requires explicit empty evidence despite a legacy local seam
# inherits: hd=python/honest-check/honest-check.hd::check_ref012 -> feature=specs/features/honest-check.feature::check_ref012 requires explicit empty evidence despite a legacy local seam -> test=python/honest-check/conformance/probe_resolved_ref012_empty.py::probe_resolved_ref012_empty
"""Exercise the legacy declaration and explicit empty evidence with the same dependency."""

from honest_check import check_ref012
from honest_design import read_hd


def probe_resolved_ref012_empty() -> list[str]:
    """The legacy local seam covers honest-parse, while set() leaves it uncovered."""
    legacy = read_hd(
        'module demo\n  fn caller : (x: str) -> str side_effect reads "honest-parse.parse_source"\n'
    )["ok"]["modules"][0]
    manifest_deps = ["honest-parse"]
    workspace = ["honest-parse", "honest-type"]
    path = "demo/demo.hd"

    failures = []
    legacy_result = check_ref012(legacy, manifest_deps, workspace, path)
    match legacy_result:
        case []:
            pass
        case _:
            failures.append(f"legacy local seam: expected [], got {legacy_result!r}")

    resolved_result = check_ref012(set(), manifest_deps, workspace, path)
    match resolved_result:
        case [finding]:
            identity = (finding["rule_id"], finding["severity"], finding["source_location"])
            expected = ("HC-REF012", "error", path)
            match identity == expected:
                case False:
                    failures.append(f"empty resolved evidence: expected {expected!r}, got {identity!r}")

            message = finding["message"]
            for phrase in ("honest-parse", "resolved side-effect seam", "resolved pure_call"):
                match phrase in message:
                    case False:
                        failures.append(f"empty resolved evidence: message must include {phrase!r}")
        case _:
            failures.append(
                f"empty resolved evidence: expected one diagnostic, got {resolved_result!r}"
            )
    return failures
