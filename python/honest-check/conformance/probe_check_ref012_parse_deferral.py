# scenario: run_seam_rules needs no honest-parse deferral once honest-parse publishes its pure functions
# inherits: hd=python/honest-check/honest-check.hd::run_seam_rules -> feature=specs/features/honest-check.feature::run_seam_rules needs no honest-parse deferral once honest-parse publishes its pure functions -> test=python/honest-check/conformance/probe_check_ref012_parse_deferral.py::probe_check_ref012_parse_deferral
"""Parser dependency coverage requires resolved evidence in the dependency distribution."""

from pathlib import Path
from tomllib import loads

_DECLARATIONS = [
    'module checklike\n  fn check : () -> int pure_call "parselike.node_text" note "pure dependency onto parselike"\n',
    'module parselike\n  fn node_text : () -> int note "returns node text"\n',
]
_PUBLICATION = '  entry "import parselike" -> node_text\n'
_PATHS = {
    "checklike": "packages/checklike/checklike.hd",
    "parselike": "packages/parselike/parselike.hd",
}
_PRODUCTION_PATHS = {
    "honest-check": "python/honest-check/honest-check.hd",
    "honest-check-command": "python/honest-check/honest-check-command.hd",
    "honest-parse": "python/honest-parse/honest-parse.hd",
    "honest-parse-language": "python/honest-parse/honest-parse-language.hd",
    "honest-parse-tree": "python/honest-parse/honest-parse-tree.hd",
}
_PARSER_SIBLINGS = ("honest-parse-language", "honest-parse-tree")


def probe_check_ref012_parse_deferral():
    """Check publication and parser-distribution coverage through run_seam_rules."""
    from honest_check.seams import run_seam_rules
    from honest_design import read_hd

    checklike, parselike = _DECLARATIONS
    caller = read_hd(checklike)["ok"]["modules"][0]
    cases = []
    for suffix, label, expected in (
        (_PUBLICATION, "published parselike target", []),
        ("", "unpublished parselike target", [
            ("HC-REF007", "error", _PATHS["checklike"], "parselike.node_text"),
            ("HC-REF012", "error", _PATHS["checklike"], "parselike"),
        ]),
    ):
        synthetic = {
            "checklike": caller,
            "parselike": read_hd(parselike + suffix)["ok"]["modules"][0],
        }
        findings = run_seam_rules(synthetic, _PATHS, {"checklike": ["parselike"]}, ["checklike"])
        cases.append((label, findings, expected))

    root = Path(__file__).resolve().parents[3]
    declarations = {
        name: read_hd((root / path).read_text(encoding="utf-8"))["ok"]["modules"][0]
        for name, path in _PRODUCTION_PATHS.items()
    }
    manifest = loads((root / "python/honest-check/pyproject.toml").read_text(encoding="utf-8"))
    manifest_deps = {"honest-check": manifest["project"]["dependencies"]}
    checker = declarations["honest-check"]
    # Remove the direct parser seam while preserving the real pure_call annotations.
    pure_only = {
        **declarations,
        "honest-check": {
            **checker,
            "functions": [
                {
                    **function,
                    "side_effects": list(filter(
                        lambda effect: effect["target"] != "honest-parse.parse",
                        function["side_effects"],
                    )),
                }
                for function in checker["functions"]
            ],
        },
    }
    # Exact targets still resolve, but their paths no longer tie them to honest-parse.
    split_paths = {
        **_PRODUCTION_PATHS,
        **{name: f"python/{name}/{name}.hd" for name in _PARSER_SIBLINGS},
    }
    uncovered = [("HC-REF012", "error", _PRODUCTION_PATHS["honest-check"], "honest-parse")]
    for label, modules, paths, expected in (
        ("production declarations", declarations, _PRODUCTION_PATHS, []),
        ("production parser seam alone", declarations, split_paths, []),
        ("production parser sibling pure calls alone", pure_only, _PRODUCTION_PATHS, []),
        ("production parser pure calls outside the dependency folder", pure_only, split_paths, uncovered),
    ):
        findings = run_seam_rules(modules, paths, manifest_deps, ["honest-check"])
        cases.append((label, findings, expected))
    return [
        f"{label}: expected {expected!r}; got {findings!r}"
        for label, findings, expected in filter(
            lambda case: not _matches(case[1], case[2]), cases
        )
    ]


def _matches(findings, expected):
    return len(findings) == len(expected) and all(
        (finding["rule_id"], finding["severity"], finding["source_location"]) == (rule, severity, path)
        and name in finding["message"]
        for finding, (rule, severity, path, name) in zip(findings, expected)
    )
