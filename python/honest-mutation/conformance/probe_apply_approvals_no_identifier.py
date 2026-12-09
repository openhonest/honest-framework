# scenario: apply_approvals assigns no identifier from the present record
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::apply_approvals -> feature=specs/features/honest-mutation.feature::apply_approvals assigns no identifier from the present record -> test=python/honest-mutation/conformance/probe_apply_approvals_no_identifier.py::probe_apply_approvals_no_identifier
"""apply_approvals assigns no identifier from the present record."""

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


def probe_apply_approvals_no_identifier():
    bad = []
    c1, e1 = pair("label-a")
    got = apply_approvals([e1], [c1], {"label-a": "see rules.py line 4"})
    check(bad, "approval", got[0]["approval"] if got else None, {"reason_sha256": sha(b"see rules.py line 4")})
    return bad
