# scenario: read_run_files carries each identified parser binary under a path-free role label
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::read_run_files -> feature=specs/features/honest-mutation.feature::read_run_files carries each identified parser binary under a path-free role label -> test=python/honest-mutation/conformance/probe_read_run_files_artifacts.py::probe_read_run_files_artifacts
"""read_run_files carries each identified parser binary under a path-free role label."""

import honest_parse
import pathlib
import sys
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


REQUIRED = ["artifact:tree_sitter._binding", "artifact:tree_sitter_python._binding"]


def probe_read_run_files_artifacts():
    bad = []
    with tempfile.TemporaryDirectory() as tmp:
        got = read_run_files(build_tree(tmp), "check")
    for label in REQUIRED:
        loaded = pathlib.Path(sys.modules[label.removeprefix("artifact:")].__file__).read_bytes()
        check(bad, label, (got["contents"].get(label) == loaded, got["kinds"].get(label)), (True, "parser_artifact"))
    labels = [p for p, k in got["kinds"].items() if k == "parser_artifact"]
    check(bad, "path-free", [p for p in labels if not p.startswith("artifact:tree_sitter") or "/" in p or p.endswith((".so", ".pyd"))], [])
    check(bad, "unverified and fault", (got["unverified_artifacts"], got["fault"]), ([], None))
    return bad
