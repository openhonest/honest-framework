# scenario: compare_reports names each differing value and sorts by field
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::compare_reports -> feature=specs/features/honest-mutation.feature::compare_reports names each differing value and sorts by field -> test=python/honest-mutation/conformance/probe_compare_reports_difference_names.py::probe_compare_reports_difference_names
"""compare_reports names each differing value and sorts by field."""

import hashlib
import json

from honest_mutation.report import compare_reports

def H(c):
    return c * 64

def SPAN(a, b):
    return {"start_byte": a, "end_byte": b}

def IDENT(unit="honest-check/src/honest_check/a.py", unit_sha256=H("a"), change_kind="compare", span=(10, 12), original_sha256=H("1"), replacement_sha256=H("2"), generator=None):
    return {"unit": unit, "unit_sha256": unit_sha256, "change_kind": change_kind, "span": None if span is None else SPAN(*span), "generator_evidence_sha256": generator, "original_sha256": original_sha256, "replacement_sha256": replacement_sha256}

def ENTRY(identity, observation="caught", cause=None, anchor=None, approval=None):
    return {"identity": identity, "anchor": None if anchor is None else {"definition_sha256": anchor[0], "span": SPAN(*anchor[1])}, "observation": observation, "cause": cause, "approval": approval, "shared_run": None}

def UNIT(path="honest-check/src/honest_check/a.py", sha256=H("a"), in_scope=True, definitions=()):
    return {"path": path, "sha256": sha256, "in_scope": in_scope, "definitions": None if definitions is None else [{"sha256": d, "span": SPAN(0, 40)} for d in definitions]}

def REPORT(entries, **over):
    base = {"format_major": 1, "format_minor": 0, "complete": True, "incomplete_cause": None, "baseline": "passed", "module": "check", "only": None,
            "files": [{"path": "honest-check/conformance/run_conformance.py", "kind": "suite", "sha256": H("c")}],
            "units": [UNIT()], "generator_sha256": H("d"), "runtime": {"implementation": "cpython", "version": "3.13.0"}, "dependency_sha256": H("e"),
            "bounds": {"timeout_seconds": 30, "deadline_seconds": 45, "memory_bytes": 536870912}, "unverified_artifacts": [], "units_without_inventory": [], "entries": entries, "unmatched_approvals": [], "gate_verdict": "passed"}
    return {**base, **over}

def DOC(report):
    rest = {k: v for k, v in report.items() if k not in ("format_major", "format_minor")}
    return (json.dumps({**rest, "format": {"major": report["format_major"], "minor": report["format_minor"]}}, sort_keys=True, separators=(",", ":")) + "\n").encode()

def DEC(report):
    return {"report": report, "sha256": None if report is None else hashlib.sha256(DOC(report)).hexdigest()}

def CHECK(bad, name, got, expect):
    if got != expect:
        bad.append(f"{name}: got {got!r}, expected {expect!r}")

def VERDICTS(comparison):
    return sorted(((v["identity"]["change_kind"], v["result"], v["rule"]) for v in comparison["not_held"]), key=repr)


def probe_compare_reports_difference_names():
    bad = []
    f = {"path": "p/conf.py", "kind": "suite", "sha256": H("c")}
    a = REPORT([], files=[f], units=[UNIT("p/u.py", H("a"), True)])
    b = REPORT([], files=[{**f, "sha256": H("b")}, {"path": "p/added.py", "kind": "suite", "sha256": H("6")}], units=[UNIT("p/u.py", H("a"), False)],
               generator_sha256=H("8"), runtime={"implementation": "cpython", "version": "3.13.1"}, dependency_sha256=H("7"), bounds={**a["bounds"], "timeout_seconds": 60})
    def D(field, earlier, later):
        return {"field": field, "earlier": earlier, "later": later}
    CHECK(bad, "differences", compare_reports(DEC(a), DEC(b))["differences"], [
        D("bounds.timeout_seconds", "30", "60"), D("dependency_sha256", H("e"), H("7")), D("file:p/added.py", None, H("6")), D("file:p/conf.py", H("c"), H("b")),
        D("generator_sha256", H("d"), H("8")), D("runtime.version", "3.13.0", "3.13.1"), D("scope:p/u.py", "in_scope", "left_out")])
    return bad
