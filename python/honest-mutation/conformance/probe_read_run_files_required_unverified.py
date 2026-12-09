# scenario: read_run_files lists a required parser binary it cannot identify as unverified and not as a fault
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::read_run_files -> feature=specs/features/honest-mutation.feature::read_run_files lists a required parser binary it cannot identify as unverified and not as a fault -> test=python/honest-mutation/conformance/probe_read_run_files_required_unverified.py::probe_read_run_files_required_unverified
"""read_run_files lists a required parser binary it cannot identify as unverified and not as a fault."""

import importlib.util
import honest_mutation.report as mutate_report
import os
import pathlib
import shutil
import subprocess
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


# The real streams need a child process. A plain import there would load the source on disk,
# so the child is handed the source this process loaded, as in honest-test's probe_io_monitor.
HANDOFF = """
import sys, types
_loaded = types.ModuleType("honest_mutation.report")
_loaded.__file__ = sys.argv.pop(2)
sys.modules[_loaded.__name__] = _loaded
exec(compile(sys.argv.pop(1), _loaded.__file__, "exec"), _loaded.__dict__)
"""


def loaded_source():
    spec = mutate_report.__spec__
    return [spec.loader.get_source(spec.name), mutate_report.__file__]


def unreadable_binding(package, tmp):
    """Load a copy of one grammar package in a child, make its compiled file unreadable, then read the run inputs."""
    site = pathlib.Path(tmp, "site")
    shutil.copytree(pathlib.Path(importlib.util.find_spec(package).origin).parent, site / package)
    root = build_tree(pathlib.Path(tmp, "root"))
    code = f"""
import os, sys, honest_parse
from honest_mutation.report import read_run_files
binary = sys.modules["{package}._binding"].__file__
copied = os.path.realpath(binary).startswith(os.path.realpath({str(site)!r}))
os.chmod(binary, 0)
got = read_run_files({root!r}, "check")
label = "artifact:{package}._binding"
print(repr((copied, got["unverified_artifacts"], got["kinds"].get(label), label in got["contents"], got["fault"])))
"""
    here = os.pathsep.join(p for p in sys.path if p)
    env = {**os.environ, "PYTHONPATH": os.pathsep.join([str(site), here]), "PYTHONDONTWRITEBYTECODE": "1"}
    done = subprocess.run([sys.executable, "-c", HANDOFF + code, *loaded_source()], capture_output=True, text=True, env=env, timeout=60)
    return done.returncode, done.stdout.strip()


def probe_read_run_files_required_unverified():
    bad = []
    with tempfile.TemporaryDirectory() as tmp:
        label = "artifact:tree_sitter_python._binding"
        code, out = unreadable_binding("tree_sitter_python", tmp)
        check(bad, "exit", code, 0)
        check(bad, "answer", out.replace(repr("parser_artifact"), "None"), repr((True, [label], None, False, None)))
    return bad
