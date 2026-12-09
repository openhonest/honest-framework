# scenario: apply_approvals marks a recorded change by the reason digest only
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::apply_approvals -> feature=specs/features/honest-mutation.feature::apply_approvals marks a recorded change by the reason digest only -> test=python/honest-mutation/conformance/probe_apply_approvals_digest.py::probe_apply_approvals_digest
"""apply_approvals marks a recorded change by the reason digest only."""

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


def probe_apply_approvals_digest():
    bad = []
    (c1, e1), (c2, e2) = pair("LABEL-ONE"), pair("LABEL-TWO", "caught")
    reason = "SOURCE-QUOTE x = 1 \u00e9"
    got = apply_approvals([e1, e2], [c1, c2], {"LABEL-ONE": reason})
    check(bad, "approvals", [e["approval"] for e in got], [{"reason_sha256": sha(reason.encode())}, None])
    check(bad, "leaks", [w for w in ("LABEL-ONE", "LABEL-TWO", "SOURCE-QUOTE") if w in repr(got)], [])
    check(bad, "observations", [(e["observation"], e["cause"]) for e in got], [("survived", None), ("caught", None)])
    return bad
