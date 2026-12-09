# scenario: encode_report writes canonical JSON bytes
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::encode_report -> feature=specs/features/honest-mutation.feature::encode_report writes canonical JSON bytes -> test=python/honest-mutation/conformance/probe_encode_report_canonical.py::probe_encode_report_canonical
"""encode_report writes canonical JSON bytes."""

from honest_mutation.report import encode_report


def check(bad, label, got, expect):
    if got != expect:
        bad.append(f"{label}: got {got!r}, expected {expect!r}")


def probe_encode_report_canonical():
    bad = []
    report = {"format_major": 1, "format_minor": 0, "complete": False, "incomplete_cause": None, "baseline": None, "module": "ch\u00e9ck", "only": None, "files": [], "units": [],
              "generator_sha256": None, "runtime": None, "dependency_sha256": None, "bounds": None, "units_without_inventory": [], "entries": [], "unmatched_approvals": [], "gate_verdict": None}
    expected = (b'{"baseline":null,"bounds":null,"complete":false,"dependency_sha256":null,"entries":[],"files":[],"format":{"major":1,"minor":0},"gate_verdict":null,'
                b'"generator_sha256":null,"incomplete_cause":null,"module":"ch\\u00e9ck","only":null,"runtime":null,"units":[],"units_without_inventory":[],"unmatched_approvals":[]}\n')
    check(bad, "bytes", encode_report(report), expected)
    return bad
