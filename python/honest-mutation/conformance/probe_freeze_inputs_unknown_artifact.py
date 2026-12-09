# scenario: freeze_inputs gives a null digest to a parser binary recorded as unknown
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::freeze_inputs -> feature=specs/features/honest-mutation.feature::freeze_inputs gives a null digest to a parser binary recorded as unknown -> test=python/honest-mutation/conformance/probe_freeze_inputs_unknown_artifact.py::probe_freeze_inputs_unknown_artifact
"""freeze_inputs gives a null digest to a parser binary recorded as unknown."""

from honest_mutation.report import freeze_inputs


def check(bad, label, got, expect):
    if got != expect:
        bad.append(f"{label}: got {got!r}, expected {expect!r}")


A, B = "honest-check/src/honest_check/a.py", "honest-check/src/honest_check/b.py"


def run_files(contents):
    return {"contents": contents, "kinds": {p: "mutated_source" for p in contents}, "set_aside": None, "set_aside_read": None, "unverified_artifacts": [], "fault": None}


RUNTIME = {"implementation": "cpython", "version": "3.13.0"}
REQUEST = {"requested": True, "path": "out.json", "selectors": ["check"], "fault": None}


def probe_freeze_inputs_unknown_artifact():
    bad = []
    files = run_files({"uv.lock": b"v\n"})
    files["kinds"] = {"uv.lock": "configuration", "artifact:tree_sitter_css._binding": "parser_artifact"}
    got = freeze_inputs(REQUEST, files, RUNTIME, {})
    check(bad, "unknown", [f for f in got["files"] if f["kind"] == "parser_artifact"], [{"path": "artifact:tree_sitter_css._binding", "kind": "parser_artifact", "sha256": None}])
    return bad
