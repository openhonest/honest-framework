# scenario: parse_report_option separates one accepted option from one selector
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::parse_report_option -> feature=specs/features/honest-mutation.feature::parse_report_option separates one accepted option from one selector -> test=python/honest-mutation/conformance/probe_parse_report_option_accepted.py::probe_parse_report_option_accepted
"""parse_report_option separates one accepted option from one selector."""

from honest_mutation.report import parse_report_option


def check(bad, label, got, expect):
    if got != expect:
        bad.append(f"{label}: got {got!r}, expected {expect!r}")


def probe_parse_report_option_accepted():
    bad = []
    for name, args, expect in [("accepted", ["--evidence-report=out.json", "check:rules.py"], (True, "out.json", ["check:rules.py"], None))]:
        got = parse_report_option(args)
        fault = got["fault"]
        seen = (got["requested"], got["path"], got["selectors"], None if fault is None else fault["problem"])
        check(bad, name, seen, expect)
    return bad
