# scenario: parse_report_option faults a path holding a NUL character
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::parse_report_option -> feature=specs/features/honest-mutation.feature::parse_report_option faults a path holding a NUL character -> test=python/honest-mutation/conformance/probe_parse_report_option_nul.py::probe_parse_report_option_nul
"""parse_report_option faults a path holding a NUL character."""

from honest_mutation.report import parse_report_option


def check(bad, label, got, expect):
    if got != expect:
        bad.append(f"{label}: got {got!r}, expected {expect!r}")


def probe_parse_report_option_nul():
    bad = []
    got = parse_report_option(["--evidence-report=a\0b", "check"])
    check(bad, "request", (got["requested"], got["path"], got["selectors"], (got["fault"] or {}).get("problem")), (True, None, ["check"], "bad_option"))
    return bad
