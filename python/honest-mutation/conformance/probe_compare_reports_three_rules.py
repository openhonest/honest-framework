# scenario: compare_reports applies the exact, moved unit and moved definition rules in one comparison
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::compare_reports -> feature=specs/features/honest-mutation.feature::compare_reports applies the exact, moved unit and moved definition rules in one comparison -> test=python/honest-mutation/conformance/probe_compare_reports_three_rules.py::probe_compare_reports_three_rules
"""compare_reports applies the exact, moved unit and moved definition rules in one comparison."""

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


def probe_compare_reports_three_rules():
    bad = []
    exact = ENTRY(IDENT(unit="p/a.py", unit_sha256=H("3"), span=(10, 12)), anchor=(H("a"), (1, 3)))
    unit_old = ENTRY(IDENT(unit="p/b.py", unit_sha256=H("4"), span=(20, 22)), anchor=(H("b"), (1, 3)))
    unit_new = ENTRY(IDENT(unit="p/b2.py", unit_sha256=H("4"), span=(20, 22)), observation="survived", anchor=(H("b"), (1, 3)))
    def_old = ENTRY(IDENT(unit="p/c.py", unit_sha256=H("5"), span=(30, 32)), anchor=(H("f"), (5, 7)))
    def_new = ENTRY(IDENT(unit="p/c2.py", unit_sha256=H("6"), span=(40, 42)), observation="survived", anchor=(H("f"), (5, 7)))
    before = REPORT([exact, unit_old, def_old], units=[UNIT("p/a.py", H("3"), True, [H("a")]), UNIT("p/b.py", H("4"), True, [H("b")]), UNIT("p/c.py", H("5"), True, [H("f")])])
    after = REPORT([exact, unit_new, def_new], units=[UNIT("p/a.py", H("3"), True, [H("a")]), UNIT("p/b2.py", H("4"), True, [H("b")]), UNIT("p/c2.py", H("6"), True, [H("f")])])
    got = compare_reports(DEC(before), DEC(after))
    CHECK(bad, "answer", got["answer"], "revived")
    CHECK(bad, "not_held", got["not_held"], [{"identity": unit_old["identity"], "result": "revived", "rule": "moved_unit"},
                                           {"identity": def_old["identity"], "result": "revived", "rule": "moved_definition"}])
    return bad
