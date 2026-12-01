# scenario: run_seam_rules errors on a dependency with neither a seam nor a pure call
# inherits: hd=python/honest-check/honest-check.hd::run_seam_rules -> feature=specs/features/honest-check.feature::run_seam_rules errors on a dependency with neither a seam nor a pure call -> test=python/honest-check/conformance/probe_check_ref012_neither.py::probe_check_ref012_neither
"""Workspace dependencies require resolved evidence, including when an owner names a bad seam."""

_OWNER_PATH = "packages/app/app.hd"
_PATHS = {
    "app": _OWNER_PATH,
    "utils": "packages/utils/utils.hd",
    "honest-parse": "packages/honest-parse/honest-parse.hd",
}
_APP = "module app\n  fn caller : (x: str) -> str"
_VALID_SEAM = _APP + ' side_effect reads "honest-parse.parse_source"\n'
_BAD_SEAM = _APP + ' side_effect reads "honest-parse.interior"\n'
_COVERAGE_WORDING = ("resolved side-effect seam", "resolved pure_call")


def probe_check_ref012_neither():
    """Report missing workspace evidence and reject an owner seam to an interior function."""
    try:
        from honest_check.seams import run_seam_rules
        from honest_design import read_hd
    except ImportError as exc:
        return [f"cannot import seam probe dependencies: {exc}"]

    utils = read_hd("module utils\n  fn answer : () -> int\n")["ok"]["modules"][0]
    parse = read_hd(
        "module honest-parse\n"
        "  boundary_in fn parse_source : (x: str) -> str\n"
        "  fn interior : (x: str) -> str\n"
    )["ok"]["modules"][0]
    cases = [
        ("covered", _VALID_SEAM, {"honest-parse": parse, "utils": utils}, ["honest-parse"], []),
        (
            "mixed coverage", _VALID_SEAM, {"honest-parse": parse, "utils": utils},
            ["honest-parse", "utils"], [("HC-REF012", ("utils", *_COVERAGE_WORDING))],
        ),
        ("external only", _VALID_SEAM, {"honest-parse": parse, "utils": utils}, ["tree-sitter"], []),
        (
            "missing evidence", _APP + "\n", {"utils": utils}, ["external", "utils"],
            [("HC-REF012", ("utils", *_COVERAGE_WORDING))],
        ),
        (
            "bad owner seam", _BAD_SEAM, {"honest-parse": parse}, ["honest-parse"],
            [
                ("HC-REF007", ("caller", "honest-parse.interior")),
                ("HC-REF012", ("honest-parse", *_COVERAGE_WORDING)),
            ],
        ),
    ]

    bad = []
    for label, source, targets, dependencies, expected in cases:
        app = read_hd(source)["ok"]["modules"][0]
        findings = run_seam_rules(
            declarations={"app": app, **targets},
            paths={name: _PATHS[name] for name in ("app", *targets)},
            manifest_deps={"app": dependencies},
            in_scope=["app"],
        )
        actual = [
            (finding["rule_id"], finding["severity"], finding["source_location"])
            for finding in findings
        ]
        expected_triples = [(rule, "error", _OWNER_PATH) for rule, _ in expected]
        if actual != expected_triples:
            bad.append(f"{label}: run_seam_rules returned {actual!r}, expected {expected_triples!r}")
            continue
        for finding, (rule, fragments) in zip(findings, expected, strict=True):
            missing = [fragment for fragment in fragments if fragment not in finding["message"]]
            if missing:
                bad.append(
                    f"{label}: {rule} message {finding['message']!r} is missing {missing!r}"
                )
    return bad
