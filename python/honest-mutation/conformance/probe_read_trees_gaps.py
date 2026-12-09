# scenario: read_trees gives a gap and no root for a source that does not parse cleanly
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::read_trees -> feature=specs/features/honest-mutation.feature::read_trees gives a gap and no root for a source that does not parse cleanly -> test=python/honest-mutation/conformance/probe_read_trees_gaps.py::probe_read_trees_gaps
"""read_trees gives a gap and no root for a source that does not parse cleanly."""

from honest_mutation.report import read_trees


def check(bad, label, got, expect):
    if got != expect:
        bad.append(f"{label}: got {got!r}, expected {expect!r}")


A, B = "honest-check/src/honest_check/a.py", "honest-check/src/honest_check/b.py"


def run_files(contents):
    return {"contents": contents, "kinds": {p: "mutated_source" for p in contents}, "set_aside": None, "set_aside_read": None, "unverified_artifacts": [], "fault": None}


def probe_read_trees_gaps():
    bad = []
    rows = [("not utf-8", b"x = '\xff'\n", "not_utf8"), ("error", b"def (:\n", "syntax_error"), ("missing", b"f(1\n", "syntax_error")]
    for name, source, gap in rows:
        try:
            check(bad, name, read_trees(run_files({A: source}), "check").get(A), {"root": None, "gap": gap})
        except Exception as error:
            bad.append(f"{name}: raised {type(error).__name__}")
    return bad
