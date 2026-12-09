# scenario: assemble_report finds a repeated identity across differing generator evidence and keeps every entry
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::assemble_report -> feature=specs/features/honest-mutation.feature::assemble_report finds a repeated identity across differing generator evidence and keeps every entry -> test=python/honest-mutation/conformance/probe_assemble_report_repeated_identity.py::probe_assemble_report_repeated_identity
"""assemble_report finds a repeated identity across differing generator evidence and keeps every entry."""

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


def probe_assemble_report_repeated_identity():
    bad = []
    one = entry()
    one["identity"]["generator_evidence_sha256"] = "1" * 64
    two = entry(observation="survived", approval={"reason_sha256": "f" * 64})
    two["identity"]["generator_evidence_sha256"] = "2" * 64
    two.update({"anchor": {"definition_sha256": "e" * 64, "span": {"start_byte": 0, "end_byte": 5}}, "cause": "harness_fault", "shared_run": 4})
    expected = [{**one, "identity": dict(one["identity"])}, {**two, "identity": dict(two["identity"])}]
    got = assemble_report(frozen(), after(), BOUNDS, capture(1), [one, two])
    check(bad, "cause", (got["complete"], got["incomplete_cause"]), (False, "harness_fault"))
    check(bad, "entries", got["entries"], expected)
    control = assemble_report(frozen(), after(), BOUNDS, capture(1), [entry(), entry(3)])
    check(bad, "control, two identities", (control["complete"], control["incomplete_cause"]), (True, None))
    return bad
