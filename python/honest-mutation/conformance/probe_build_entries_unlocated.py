# scenario: build_entries never estimates a span for unlocated changes and lists equal ones separately
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::build_entries -> feature=specs/features/honest-mutation.feature::build_entries never estimates a span for unlocated changes and lists equal ones separately -> test=python/honest-mutation/conformance/probe_build_entries_unlocated.py::probe_build_entries_unlocated
"""build_entries never estimates a span for unlocated changes and lists equal ones separately."""

import hashlib

from honest_mutation.report import build_entries


def check(bad, label, got, expect):
    if got != expect:
        bad.append(f"{label}: got {got!r}, expected {expect!r}")


def sha(data):
    return hashlib.sha256(data).hexdigest()


UNIT = "honest-check/src/honest_check/rules.py"
SOURCE = b"class C:\n    def m(self):\n        return 1 + 2\n"
CLASS = SOURCE[0:46]
METHOD = SOURCE[13:46]
FROZEN = {"units": [{"path": UNIT, "sha256": sha(SOURCE), "in_scope": True, "definitions": [
    {"sha256": sha(CLASS), "span": {"start_byte": 0, "end_byte": 46}},
    {"sha256": sha(METHOD), "span": {"start_byte": 13, "end_byte": 46}}]}],
    "module": "check", "only": None, "files": [{"path": UNIT, "kind": "mutated_source", "sha256": sha(SOURCE)}],
    "generator_sha256": "a" * 64, "runtime": {"implementation": "cpython", "version": "3.13.0"}, "dependency_sha256": "b" * 64, "approvals": {}, "unverified_artifacts": []}


def change(observation="survived", cause=None, span=(43, 44), label="label-a", location="line 3", original="+", replacement="-"):
    return {"unit": UNIT, "change_kind": "arith", "span": None if span is None else {"start_byte": span[0], "end_byte": span[1]},
            "location": location, "original": original, "replacement": replacement, "label": label, "observation": observation, "cause": cause, "law": None}


def probe_build_entries_unlocated():
    bad = []
    got = build_entries(FROZEN, [change(span=None), change(span=None)])
    evidence = sha(b"\x01" + (5).to_bytes(8, "big") + b"arith" + b"\x01" + (6).to_bytes(8, "big") + b"line 3" + b"\x01" + (1).to_bytes(8, "big") + b"+" + b"\x01" + (1).to_bytes(8, "big") + b"-")
    check(bad, "count", len(got), 2)
    check(bad, "unlocated", [(e["identity"]["span"], e["identity"]["generator_evidence_sha256"], e["anchor"]) for e in got], [(None, evidence, None)] * 2)
    return bad
