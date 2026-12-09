# scenario: apply_approvals marks a harness fault without excusing it
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::apply_approvals -> feature=specs/features/honest-mutation.feature::apply_approvals marks a harness fault without excusing it -> test=python/honest-mutation/conformance/probe_apply_approvals_harness_fault.py::probe_apply_approvals_harness_fault
"""apply_approvals marks a harness fault without excusing it."""

import hashlib

from honest_mutation.report import apply_approvals


def check(bad, label, got, expect):
    if got != expect:
        bad.append(f"{label}: got {got!r}, expected {expect!r}")


def pair(label, observation="survived", cause=None):
    change = {"unit": "u.py", "change_kind": "arith", "span": {"start_byte": 1, "end_byte": 2}, "location": "line 1", "original": "+", "replacement": "-", "label": label, "observation": observation, "cause": cause}
    identity = {"unit": "u.py", "unit_sha256": "a" * 64, "change_kind": "arith", "span": {"start_byte": 1, "end_byte": 2}, "generator_evidence_sha256": None, "original_sha256": "b" * 64, "replacement_sha256": "c" * 64}
    return change, {"identity": identity, "anchor": None, "observation": observation, "cause": cause, "approval": None, "shared_run": None}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def probe_apply_approvals_harness_fault():
    bad = []
    c1, e1 = pair("label-a", "undecided", "harness_fault")
    got = apply_approvals([e1], [c1], {"label-a": "why"})
    check(bad, "entry", [(e["approval"], e["observation"], e["cause"]) for e in got], [({"reason_sha256": sha(b"why")}, "undecided", "harness_fault")])
    return bad
