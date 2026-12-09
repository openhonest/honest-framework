# scenario: report_status returns the gate status or 3
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::report_status -> feature=specs/features/honest-mutation.feature::report_status returns the gate status or 3 -> test=python/honest-mutation/conformance/probe_report_status_cases.py::probe_report_status_cases
"""report_status returns the gate status or 3."""

from honest_mutation.report import report_status


def check(bad, label, got, expect):
    if got != expect:
        bad.append(f"{label}: got {got!r}, expected {expect!r}")


def probe_report_status_cases():
    bad = []
    fault = {"problem": "input_unreadable", "remedy": "r"}
    ok = {"written": True, "fault": None}
    no = {"written": False, "fault": {"problem": "write_failed", "remedy": "r"}}
    rows = [("not requested", False, None, 1, no, 1), ("written, 0", True, None, 0, ok, 0), ("written, 1", True, None, 1, ok, 1), ("not written", True, None, 0, no, 3), ("session fault", True, fault, 0, ok, 3)]
    for name, requested, session_fault, gate, result, expect in rows:
        session = {"request": {"requested": requested, "path": "p" if requested else None, "selectors": ["check"], "fault": None}, "root": ".", "bounds": None, "frozen": None, "fault": session_fault}
        check(bad, name, report_status(session, gate, result), expect)
    return bad
