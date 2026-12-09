# scenario: finish_report returns the gate status when the requested report is written in full
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::finish_report -> feature=specs/features/honest-mutation.feature::finish_report returns the gate status when the requested report is written in full -> test=python/honest-mutation/conformance/probe_finish_report_written.py::probe_finish_report_written
"""finish_report returns the gate status when the requested report is written in full."""

import contextlib
import hashlib
import json
import os
import pathlib
import tempfile

from honest_mutation.report import finish_report


def check(bad, label, got, expect):
    if got != expect:
        bad.append(f"{label}: got {got!r}, expected {expect!r}")


RULES = "honest-check/src/honest_check/rules.py"
OTHER = "honest-check/src/honest_check/other.py"
ENGINE = "honest-test/src/honest_test/mutate.py"
SUITE = "honest-check/conformance/probe_a.py"
DATA = "honest-check/conformance/fixtures/data.txt"
ASIDE = "honest-check/conformance/mutants_setaside.json"
PYC = "honest-check/conformance/__pycache__/probe_a.pyc"
INPUTS = {
    RULES: ("mutated_source", b"def f():\n    return 1\n"),
    OTHER: ("mutated_source", b"y = 2\n"),
    ENGINE: ("loaded_source", b"z = 3\n"),
    SUITE: ("suite", b"assert True\n"),
    DATA: ("suite", b"\x00fixture\xff"),
    ASIDE: ("set_aside", b'{"label-a": "why"}'),
    "honest-check/pyproject.toml": ("configuration", b"[project]\nname = 'm'\n"),
    "pyproject.toml": ("configuration", b"[tool.uv.workspace]\n"),
    "uv.lock": ("configuration", b"version = 1\n"),
}


def build_tree(root):
    for path, data in [*((p, d) for p, (_, d) in INPUTS.items()), (PYC, b"pyc"), ("notes.txt", b"unrelated")]:
        target = pathlib.Path(root, path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    return str(root)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def request(path, selector="check", requested=True, fault=None):
    return {"requested": requested, "path": path, "selectors": [selector], "fault": fault}


BOUNDS = {"timeout_seconds": 10, "deadline_seconds": 20, "memory_bytes": 1000}


def tree_session(root, path):
    files = [{"path": p, "kind": k, "sha256": sha(d)} for p, (k, d) in sorted(INPUTS.items())]
    frozen = {
        "module": "check", "only": None, "files": files,
        "units": [{"path": p, "sha256": sha(INPUTS[p][1]), "in_scope": True, "definitions": []} for p in (OTHER, RULES)],
        "generator_sha256": "a" * 64, "runtime": {"implementation": "cpython", "version": "3.13.0"},
        "dependency_sha256": sha(INPUTS["uv.lock"][1]), "approvals": {}, "unverified_artifacts": [],
    }
    return {"request": request(path), "root": root, "bounds": BOUNDS, "frozen": frozen, "fault": None}


def capture(gate_status=0, baseline="passed", changes=(), stopped=None, unparsed=()):
    return {"baseline": baseline, "changes": list(changes), "gate_status": gate_status, "stopped": stopped, "unparsed": list(unparsed)}


def probe_finish_report_written():
    bad = []
    with tempfile.TemporaryDirectory() as tmp, contextlib.chdir(tmp):
        root = build_tree(tmp)
        path = str(pathlib.Path(root, "out.json"))
        check(bad, "status", finish_report(tree_session(root, path), capture(gate_status=1)), 1)
        doc = json.loads(pathlib.Path(path).read_bytes()) if os.path.exists(path) else {}
        check(bad, "report at path", (doc.get("module"), doc.get("gate_verdict")), ("check", "failed"))
    return bad
