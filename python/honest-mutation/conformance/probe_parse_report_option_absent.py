# scenario: parse_report_option leaves arguments without the option unchanged
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::parse_report_option -> feature=specs/features/honest-mutation.feature::parse_report_option leaves arguments without the option unchanged -> test=python/honest-mutation/conformance/probe_parse_report_option_absent.py::probe_parse_report_option_absent
"""parse_report_option leaves arguments without the option unchanged."""

from honest_mutation.report import parse_report_option


def check(bad, label, got, expect):
    if got != expect:
        bad.append(f"{label}: got {got!r}, expected {expect!r}")


def probe_parse_report_option_absent():
    bad = []
    for name, args, expect in [("absent", ["persist", "check", "--verbose"], (False, None, ["persist", "check", "--verbose"], None))]:
        got = parse_report_option(args)
        fault = got["fault"]
        seen = (got["requested"], got["path"], got["selectors"], None if fault is None else fault["problem"])
        check(bad, name, seen, expect)
    return bad
