# scenario: read_run_files turns an unreadable input into a fault without exception text
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::read_run_files -> feature=specs/features/honest-mutation.feature::read_run_files turns an unreadable input into a fault without exception text -> test=python/honest-mutation/conformance/probe_read_run_files_unreadable.py::probe_read_run_files_unreadable
"""read_run_files turns an unreadable input into a fault without exception text."""

import pathlib
import tempfile

from honest_mutation.report import read_run_files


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


def probe_read_run_files_unreadable():
    bad = []
    with tempfile.TemporaryDirectory() as tmp:
        root = build_tree(tmp)
        locked = pathlib.Path(root, RULES)
        locked.chmod(0)
        try:
            fault = read_run_files(root, "check")["fault"] or {}
            check(bad, "problem", fault.get("problem"), "input_unreadable")
            check(bad, "fields", sorted(fault), ["problem", "remedy"])
            text = str(fault.get("remedy"))
            check(bad, "leaks", [w for w in ("Traceback", "Permission denied", "Errno", "def f") if w in text], [])
        except Exception as error:
            bad.append(f"raised {type(error).__name__}")
        finally:
            locked.chmod(0o644)
    return bad
