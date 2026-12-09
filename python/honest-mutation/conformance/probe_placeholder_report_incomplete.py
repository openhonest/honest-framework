# scenario: placeholder_report is incomplete with no entries, baseline or verdict
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::placeholder_report -> feature=specs/features/honest-mutation.feature::placeholder_report is incomplete with no entries, baseline or verdict -> test=python/honest-mutation/conformance/probe_placeholder_report_incomplete.py::probe_placeholder_report_incomplete
"""placeholder_report is incomplete with no entries, baseline or verdict."""

import hashlib

from honest_mutation.report import placeholder_report


def check(bad, label, got, expect):
    if got != expect:
        bad.append(f"{label}: got {got!r}, expected {expect!r}")


def sha(data):
    return hashlib.sha256(data).hexdigest()


A, B = "honest-check/src/honest_check/a.py", "honest-check/src/honest_check/b.py"
CONTENTS = {A: b"a = 1\n", B: b"b = 2\n"}
RUNTIME = {"implementation": "cpython", "version": "3.13.0"}


def frozen(approvals=None):
    return {"module": "check", "only": None, "files": [{"path": p, "kind": "mutated_source", "sha256": sha(d)} for p, d in CONTENTS.items()],
            "units": [{"path": p, "sha256": sha(d), "in_scope": True, "definitions": []} for p, d in CONTENTS.items()],
            "generator_sha256": "a" * 64, "runtime": RUNTIME, "dependency_sha256": "b" * 64, "approvals": approvals or {}, "unverified_artifacts": []}


def after(contents=None, fault=None):
    contents = CONTENTS if contents is None else contents
    return {"contents": dict(contents), "kinds": {p: "mutated_source" for p in contents}, "set_aside": None, "set_aside_read": None, "unverified_artifacts": [], "fault": fault}


def entry(start=0, observation="caught", approval=None):
    identity = {"unit": A, "unit_sha256": sha(CONTENTS[A]), "change_kind": "num", "span": {"start_byte": start, "end_byte": start + 1}, "generator_evidence_sha256": None, "original_sha256": "c" * 64, "replacement_sha256": "d" * 64}
    return {"identity": identity, "anchor": None, "observation": observation, "cause": None, "approval": approval, "shared_run": None}


def change(label):
    return {"unit": A, "change_kind": "num", "span": {"start_byte": 0, "end_byte": 1}, "location": "line 1", "original": "1", "replacement": "2", "label": label, "observation": "caught", "cause": None}


BOUNDS = {"timeout_seconds": 10, "deadline_seconds": 20, "memory_bytes": 1000}


def probe_placeholder_report_incomplete():
    bad = []
    f = {**frozen(), "unverified_artifacts": ["artifact:tree_sitter_python._binding"]}
    check(bad, "report", placeholder_report(f, BOUNDS), {"format_major": 1, "format_minor": 1, "complete": False, "incomplete_cause": "interrupted", "baseline": None,
          "module": "check", "only": None, "files": f["files"], "units": f["units"], "generator_sha256": "a" * 64, "runtime": RUNTIME, "dependency_sha256": "b" * 64,
          "bounds": BOUNDS, "units_without_inventory": [], "entries": [], "unmatched_approvals": [], "gate_verdict": None, "unverified_artifacts": ["artifact:tree_sitter_python._binding"]})
    return bad
