# scenario: encode_report writes the law
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::encode_report -> feature=specs/features/honest-mutation.feature::encode_report writes the law -> test=python/honest-mutation/conformance/probe_encode_report_writes_the_law.py::probe_encode_report_writes_the_law
"""encode_report writes the law."""


from honest_mutation.report import encode_report


def check(bad, label, got, expect):
    if got != expect:
        bad.append(f"{label}: got {got!r}, expected {expect!r}")



def probe_encode_report_writes_the_law():
    bad = []
    entry = {"anchor": None, "approval": None, "cause": None, "identity": {"change_kind": "num", "unit": "honest-x/src/honest_x/a.py"}, "law": "law_a", "observation": "caught", "shared_run": None}
    report = {"format_major": 1, "format_minor": 1, "complete": False, "incomplete_cause": None, "baseline": None, "module": "check", "only": None, "files": [], "units": [],
              "generator_sha256": None, "runtime": None, "dependency_sha256": None, "bounds": None, "units_without_inventory": [], "entries": [entry], "unmatched_approvals": [], "gate_verdict": None}
    expected = (b'{"baseline":null,"bounds":null,"complete":false,"dependency_sha256":null,"entries":[{"anchor":null,"approval":null,"cause":null,'
                b'"identity":{"change_kind":"num","unit":"honest-x/src/honest_x/a.py"},"law":"law_a","observation":"caught","shared_run":null}],"files":[],'
                b'"format":{"major":1,"minor":1},"gate_verdict":null,"generator_sha256":null,"incomplete_cause":null,"module":"check","only":null,"runtime":null,'
                b'"units":[],"units_without_inventory":[],"unmatched_approvals":[]}\n')
    check(bad, "bytes", encode_report(report), expected)
    check(bad, "no entry key beyond the declared ones", sorted(entry), ["anchor", "approval", "cause", "identity", "law", "observation", "shared_run"])
    return bad
