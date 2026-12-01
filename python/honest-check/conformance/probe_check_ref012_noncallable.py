# scenario: run_seam_rules errors on a dependency whose only pure call is non-callable
# inherits: hd=python/honest-check/honest-check.hd::run_seam_rules -> feature=specs/features/honest-check.feature::run_seam_rules errors on a dependency whose only pure call is non-callable -> test=python/honest-check/conformance/probe_check_ref012_noncallable.py::probe_check_ref012_noncallable
"""Invalid pure calls leave the manifest dependency uncovered."""

_APP = (
    'module app\n'
    '  fn read : () -> int pure_call "utils.answer" note "reads the answer"\n'
)
_OTHER_PUBLISHED_FUNCTION = (
    '  fn other : () -> int note "a published pure function"\n'
    '  entry "import utils" -> other\n'
)
_PUBLISHED_ANSWER = '  entry "import utils" -> answer\n'
_CASES = [
    ("absent", _OTHER_PUBLISHED_FUNCTION, "HC-REF006"),
    (
        "published with side effects",
        '  fn answer : () -> int side_effect reads "file:data" note "reads a file"\n'
        + _PUBLISHED_ANSWER,
        "HC-REF007",
    ),
    (
        "published boundary_in",
        '  boundary_in fn answer : () -> int note "a boundary door"\n'
        + _PUBLISHED_ANSWER,
        "HC-REF007",
    ),
    (
        "unpublished plain function",
        _OTHER_PUBLISHED_FUNCTION
        + '  fn answer : () -> int note "an interior function"\n',
        "HC-REF007",
    ),
]
_PATHS = {"app": "packages/app/app.hd", "utils": "packages/utils/utils.hd"}


def probe_check_ref012_noncallable():
    """Each control reports the bad call first and the uncovered dependency second."""
    try:
        from honest_check.seams import run_seam_rules
    except ImportError as exc:
        return [f"cannot import run_seam_rules: {exc}"]
    from honest_design import read_hd

    app = read_hd(_APP)["ok"]["modules"][0]
    failures = []
    for case, utils_body, call_rule in _CASES:
        utils = read_hd("module utils\n" + utils_body)["ok"]["modules"][0]
        findings = run_seam_rules(
            declarations={"app": app, "utils": utils},
            paths=_PATHS,
            manifest_deps={"app": ["utils"]},
            in_scope=["app"],
        )
        expected = [
            (call_rule, "error", _PATHS["app"]),
            ("HC-REF012", "error", _PATHS["app"]),
        ]
        got = [
            (finding["rule_id"], finding["severity"], finding["source_location"])
            for finding in findings
        ]
        if got != expected:
            failures.append(f"{case}: got {got!r}, expected {expected!r}")
            continue

        for finding, name in zip(findings, ("utils.answer", "utils"), strict=True):
            if name not in finding["message"]:
                failures.append(
                    f"{case}: {finding['rule_id']} message {finding['message']!r} "
                    f"does not name {name!r}"
                )
    return failures
