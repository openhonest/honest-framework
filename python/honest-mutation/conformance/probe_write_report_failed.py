# scenario: write_report answers write_failed for an operating system error or an absent path
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::write_report -> feature=specs/features/honest-mutation.feature::write_report answers write_failed for an operating system error or an absent path -> test=python/honest-mutation/conformance/probe_write_report_failed.py::probe_write_report_failed
"""write_report answers write_failed for an operating system error or an absent path."""

import tempfile

from honest_mutation.report import write_report


def check(bad, label, got, expect):
    if got != expect:
        bad.append(f"{label}: got {got!r}, expected {expect!r}")


def probe_write_report_failed():
    bad = []
    with tempfile.TemporaryDirectory() as tmp:
        for name, path in (("missing directory", f"{tmp}/missing_dir/out.json"), ("absent path", None)):
            try:
                got = write_report(path, b"x")
                check(bad, name, (got["written"], (got["fault"] or {}).get("problem")), (False, "write_failed"))
            except Exception as error:
                bad.append(f"{name}: raised {type(error).__name__}")
    return bad
