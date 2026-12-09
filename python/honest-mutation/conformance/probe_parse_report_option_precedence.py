# scenario: parse_report_option reports bad_option ahead of selector_count
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::parse_report_option -> feature=specs/features/honest-mutation.feature::parse_report_option reports bad_option ahead of selector_count -> test=python/honest-mutation/conformance/probe_parse_report_option_precedence.py::probe_parse_report_option_precedence
"""parse_report_option reports bad_option ahead of selector_count."""

from honest_mutation.report import parse_report_option


def check(bad, label, got, expect):
    if got != expect:
        bad.append(f"{label}: got {got!r}, expected {expect!r}")


def probe_parse_report_option_precedence():
    bad = []
    for name, args, expect in [("bare, none", ["--evidence-report"], (True, None, [], "bad_option")),
      ("empty, two", ["--evidence-report=", "a", "b"], (True, None, ["a", "b"], "bad_option")),
      ("repeated, none", ["--evidence-report=a", "--evidence-report=b"], (True, None, [], "bad_option"))]:
        got = parse_report_option(args)
        fault = got["fault"]
        seen = (got["requested"], got["path"], got["selectors"], None if fault is None else fault["problem"])
        check(bad, name, seen, expect)
    return bad
