# scenario: read_trees gives a clean root for each source of the module under test
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::read_trees -> feature=specs/features/honest-mutation.feature::read_trees gives a clean root for each source of the module under test -> test=python/honest-mutation/conformance/probe_read_trees_clean.py::probe_read_trees_clean
"""read_trees gives a clean root for each source of the module under test."""

from honest_mutation.report import read_trees


def check(bad, label, got, expect):
    if got != expect:
        bad.append(f"{label}: got {got!r}, expected {expect!r}")


A, B = "honest-check/src/honest_check/a.py", "honest-check/src/honest_check/b.py"


def run_files(contents):
    return {"contents": contents, "kinds": {p: "mutated_source" for p in contents}, "set_aside": None, "set_aside_read": None, "unverified_artifacts": [], "fault": None}


def probe_read_trees_clean():
    bad = []
    files = run_files({A: b"def f():\n    return 1\n", B: b"x = 1\n"})
    for path, kind in (("honest-other/src/honest_other/o.py", "loaded_source"), ("honest-check/conformance/probe_a.py", "suite"), ("uv.lock", "configuration")):
        files["contents"][path], files["kinds"][path] = b"y = 2\n", kind
    got = read_trees(files, "check")
    check(bad, "paths", sorted(got), [A, B])
    check(bad, "clean", {p: (t["gap"], t["root"] is not None and t["root"].end_byte) for p, t in got.items()}, {A: (None, 22), B: (None, 6)})
    return bad
