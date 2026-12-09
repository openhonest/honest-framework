# scenario: parse_report_option faults an empty or repeated option and a wrong selector count
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::parse_report_option -> feature=specs/features/honest-mutation.feature::parse_report_option faults an empty or repeated option and a wrong selector count -> test=python/honest-mutation/conformance/probe_parse_report_option_faults.py::probe_parse_report_option_faults
"""parse_report_option faults an empty or repeated option and a wrong selector count."""

from honest_mutation.report import parse_report_option


def check(bad, label, got, expect):
    if got != expect:
        bad.append(f"{label}: got {got!r}, expected {expect!r}")


def probe_parse_report_option_faults():
    bad = []
    for name, args, expect in [("empty", ["--evidence-report=", "check"], (True, None, ["check"], "bad_option")),
      ("repeated", ["--evidence-report=a", "--evidence-report=b", "check"], (True, None, ["check"], "bad_option")),
      ("no selector", ["--evidence-report=a"], (True, None, [], "selector_count")),
      ("two selectors", ["--evidence-report=a", "check", "persist"], (True, None, ["check", "persist"], "selector_count"))]:
        got = parse_report_option(args)
        fault = got["fault"]
        seen = (got["requested"], got["path"], got["selectors"], None if fault is None else fault["problem"])
        check(bad, name, seen, expect)
    return bad
