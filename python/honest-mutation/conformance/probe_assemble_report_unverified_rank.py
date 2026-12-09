# scenario: assemble_report ranks an unverified artifact below every other cause
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::assemble_report -> feature=specs/features/honest-mutation.feature::assemble_report ranks an unverified artifact below every other cause -> test=python/honest-mutation/conformance/probe_assemble_report_unverified_rank.py::probe_assemble_report_unverified_rank
"""assemble_report ranks an unverified artifact below every other cause."""

import hashlib

from honest_mutation.report import assemble_report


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


def capture(gate_status=0, baseline="passed", changes=(), stopped=None, unparsed=()):
    return {"baseline": baseline, "changes": list(changes), "gate_status": gate_status, "stopped": stopped, "unparsed": list(unparsed)}


NEW = "honest-check/src/honest_check/new.py"
LABEL = "artifact:tree_sitter_python._binding"
OTHER_LABEL = "artifact:tree_sitter._binding"


def probe_assemble_report_unverified_rank():
    bad = []
    fault = {"problem": "input_unreadable", "remedy": "r"}
    rows = [("stopped", after(), capture(stopped="interrupted"), [entry()], "interrupted"),
            ("failed", after(), capture(baseline="failed"), [entry()], "baseline_failed"),
            ("undecided", after(), capture(baseline="undecided"), [entry()], "baseline_undecided"),
            ("unparsed", after(), capture(unparsed=[B]), [entry()], "inventory_unavailable"),
            ("second read", after(fault=fault), capture(), [entry()], "harness_fault"),
            ("changed", after({**CONTENTS, A: b"a = 9\n"}), capture(), [entry()], "inputs_changed"),
            ("duplicate", after(), capture(), [entry(), entry()], "harness_fault"),
            ("not run", after(), capture(), [entry(observation="not_run")], "interrupted")]
    for name, second, seen, entries, cause in rows:
        got = assemble_report({**frozen(), "unverified_artifacts": [LABEL]}, second, BOUNDS, seen, entries)
        check(bad, name, (got["incomplete_cause"], got["gate_verdict"], got["unverified_artifacts"]), (cause, None, [LABEL]))
    return bad
