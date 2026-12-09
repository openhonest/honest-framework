# scenario: open_report opens a valid request through begin_report
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::open_report -> feature=specs/features/honest-mutation.feature::open_report opens a valid request through begin_report -> test=python/honest-mutation/conformance/probe_open_report_valid.py::probe_open_report_valid
"""open_report opens a valid request through begin_report."""

import contextlib
import json
import pathlib
import tempfile

from honest_mutation.report import open_report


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


BOUNDS = {"timeout_seconds": 10, "deadline_seconds": 20, "memory_bytes": 1000}


def probe_open_report_valid():
    bad = []
    with tempfile.TemporaryDirectory() as tmp, contextlib.chdir(tmp):
        root = build_tree(tmp)
        got = open_report(["--evidence-report=out.json", "check"], root, BOUNDS)
        check(bad, "session fault", got["fault"], None)
        check(bad, "frozen module", (got["frozen"] or {}).get("module"), "check")
        out = pathlib.Path("out.json")
        doc = json.loads(out.read_bytes()) if out.exists() else {}
        check(bad, "report", (doc.get("complete"), doc.get("incomplete_cause")), (False, "interrupted"))
    return bad
