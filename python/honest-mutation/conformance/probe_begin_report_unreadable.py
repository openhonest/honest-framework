# scenario: begin_report records an unreadable input as the session fault without stopping the gate
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::begin_report -> feature=specs/features/honest-mutation.feature::begin_report records an unreadable input as the session fault without stopping the gate -> test=python/honest-mutation/conformance/probe_begin_report_unreadable.py::probe_begin_report_unreadable
"""begin_report records an unreadable input as the session fault without stopping the gate."""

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


def probe_begin_report_unreadable():
    bad = []
    with tempfile.TemporaryDirectory() as tmp, contextlib.chdir(tmp):
        root = build_tree(tmp)
        locked = pathlib.Path(root, "uv.lock")
        locked.chmod(0)
        try:
            got = begin_report([f"--evidence-report={root}/out.json", "check"], root, BOUNDS)
            check(bad, "fault problem", (got["fault"] or {}).get("problem"), "input_unreadable")
        except Exception as error:
            bad.append(f"raised {type(error).__name__}")
        finally:
            locked.chmod(0o644)
    return bad
