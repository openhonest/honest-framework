# scenario: decode_report refuses records that contradict an unverified artifact
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::decode_report -> feature=specs/features/honest-mutation.feature::decode_report refuses records that contradict an unverified artifact -> test=python/honest-mutation/conformance/probe_decode_report_artifact_contradictions.py::probe_decode_report_artifact_contradictions
"""decode_report refuses records that contradict an unverified artifact."""

import hashlib
import json

from honest_mutation.report import decode_report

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


def READ(data, defect=None):
    """The ReportRead of these bytes; each row states its own defect."""
    if data is None:
        return {"data": None, "document": None}
    return {"data": data, "document": {"value": None if defect else json.loads(data), "defect": defect}}


def probe_decode_report_artifact_contradictions():
    bad = []
    stopped = {"complete": False, "gate_verdict": None}
    rows = [("complete naming an artifact", REPORT([], unverified_artifacts=["artifact:tree_sitter_python._binding"])),
            ("cause with no artifact", REPORT([], incomplete_cause="artifact_identity_unverified", **stopped)),
            ("passed with another cause", REPORT([], complete=False, incomplete_cause="interrupted", gate_verdict="passed")),
            ("null digest on configuration", REPORT([], files=[{"path": "uv.lock", "kind": "configuration", "sha256": None}]))]
    control = REPORT([], incomplete_cause="interrupted", **stopped)
    CHECK(bad, "control accepts", decode_report(READ(DOC(control)))["report"] is None, False)
    for name, report in rows:
        try:
            CHECK(bad, name, decode_report(READ(DOC(report)))["report"], None)
        except Exception as error:
            bad.append(f"{name}: raised {type(error).__name__}")
    return bad
