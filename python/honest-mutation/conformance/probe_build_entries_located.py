# scenario: build_entries gives a located change a span identity and an anchor in the smallest definition
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::build_entries -> feature=specs/features/honest-mutation.feature::build_entries gives a located change a span identity and an anchor in the smallest definition -> test=python/honest-mutation/conformance/probe_build_entries_located.py::probe_build_entries_located
"""build_entries gives a located change a span identity and an anchor in the smallest definition."""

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


def probe_build_entries_located():
    bad = []
    got = build_entries(FROZEN, [change()])
    check(bad, "identity", got[0]["identity"] if got else None, {"unit": UNIT, "unit_sha256": sha(SOURCE), "change_kind": "arith", "span": {"start_byte": 43, "end_byte": 44},
          "generator_evidence_sha256": None, "original_sha256": sha(b"+"), "replacement_sha256": sha(b"-")})
    check(bad, "anchor", got[0]["anchor"] if got else None, {"definition_sha256": sha(METHOD), "span": {"start_byte": 30, "end_byte": 31}})
    return bad
