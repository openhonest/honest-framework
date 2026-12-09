# scenario: begin_report writes no placeholder for a malformed set-aside record
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::begin_report -> feature=specs/features/honest-mutation.feature::begin_report writes no placeholder for a malformed set-aside record -> test=python/honest-mutation/conformance/probe_begin_report_malformed.py::probe_begin_report_malformed
"""begin_report writes no placeholder for a malformed set-aside record."""

import contextlib
import pathlib
import tempfile

from honest_mutation.report import begin_report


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


def probe_begin_report_malformed():
    bad = []
    with tempfile.TemporaryDirectory() as tmp, contextlib.chdir(tmp):
        root = build_tree(tmp)
        pathlib.Path(root, ASIDE).write_bytes(b"[1]")
        out = pathlib.Path(root, "out.json")
        out.write_bytes(b"older\n")
        try:
            got = begin_report([f"--evidence-report={out}", "check"], root, BOUNDS)
            check(bad, "fault problem", (got["fault"] or {}).get("problem"), "set_aside_malformed")
            check(bad, "frozen", got["frozen"] is None, True)
        except Exception as error:
            bad.append(f"raised {type(error).__name__}")
        check(bad, "older report", out.read_bytes() == b"older\n", True)
        pathlib.Path(root, ASIDE).write_bytes(b'{"label-a": "\\ud800"}')
        try:
            got = begin_report([f"--evidence-report={out}", "check"], root, BOUNDS)
            check(bad, "surrogate fault problem", (got["fault"] or {}).get("problem"), "set_aside_malformed")
        except Exception as error:
            bad.append(f"surrogate raised {type(error).__name__}")
        check(bad, "older report after surrogate", out.read_bytes() == b"older\n", True)
    return bad
