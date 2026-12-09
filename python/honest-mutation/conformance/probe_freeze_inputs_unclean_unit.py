# scenario: freeze_inputs records NOTHING definitions for a unit without a clean root
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::freeze_inputs -> feature=specs/features/honest-mutation.feature::freeze_inputs records NOTHING definitions for a unit without a clean root -> test=python/honest-mutation/conformance/probe_freeze_inputs_unclean_unit.py::probe_freeze_inputs_unclean_unit
"""freeze_inputs records NOTHING definitions for a unit without a clean root."""

import honest_parse

from honest_mutation.report import freeze_inputs


def check(bad, label, got, expect):
    if got != expect:
        bad.append(f"{label}: got {got!r}, expected {expect!r}")


A, B = "honest-check/src/honest_check/a.py", "honest-check/src/honest_check/b.py"


def run_files(contents):
    return {"contents": contents, "kinds": {p: "mutated_source" for p in contents}, "set_aside": None, "set_aside_read": None, "unverified_artifacts": [], "fault": None}


RUNTIME = {"implementation": "cpython", "version": "3.13.0"}
REQUEST = {"requested": True, "path": "out.json", "selectors": ["check"], "fault": None}


def probe_freeze_inputs_unclean_unit():
    bad = []
    files = run_files({A: b"def (:\n", B: b"x = 1\n", "uv.lock": b"v\n"})
    files["kinds"]["uv.lock"] = "configuration"
    trees = {A: {"root": None, "gap": "syntax_error"}, B: {"root": honest_parse.parse(b"x = 1\n", "python").root_node, "gap": None}}
    got = freeze_inputs(REQUEST, files, RUNTIME, trees)
    check(bad, "definitions", {u["path"]: u["definitions"] for u in got["units"]}, {A: None, B: []})
    check(bad, "digested", all(u["sha256"] for u in got["units"]) and len(got["units"]) == 2, True)
    return bad
