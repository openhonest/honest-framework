# scenario: build_entries keeps a worker failure as undecided with harness_fault
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::build_entries -> feature=specs/features/honest-mutation.feature::build_entries keeps a worker failure as undecided with harness_fault -> test=python/honest-mutation/conformance/probe_build_entries_worker_failure.py::probe_build_entries_worker_failure
"""build_entries keeps a worker failure as undecided with harness_fault."""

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


def probe_build_entries_worker_failure():
    bad = []
    got = build_entries(FROZEN, [change("undecided", "harness_fault"), change("caught")])
    check(bad, "observations", [(e["observation"], e["cause"]) for e in got], [("undecided", "harness_fault"), ("caught", None)])
    return bad
