# scenario: finish_report returns 3 when the requested report cannot be written, for a passed and a failed gate
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::finish_report -> feature=specs/features/honest-mutation.feature::finish_report returns 3 when the requested report cannot be written, for a passed and a failed gate -> test=python/honest-mutation/conformance/probe_finish_report_unwritable.py::probe_finish_report_unwritable
"""finish_report returns 3 when the requested report cannot be written, for a passed and a failed gate."""

import hashlib
import honest_mutation.report as mutate_report
import os
import pathlib
import subprocess
import sys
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


def isolated(code):
    """Run code in a fresh interpreter that imports the same mutate_report, and return (stdout, stderr)."""
    here = os.pathsep.join(p for p in sys.path if p)
    env = {**os.environ, "PYTHONPATH": here, "PYTHONDONTWRITEBYTECODE": "1"}
    done = subprocess.run([sys.executable, "-c", HANDOFF + code, *loaded_source()], capture_output=True, text=True, env=env, timeout=60)
    return done.returncode, done.stdout, done.stderr


def probe_finish_report_unwritable():
    bad = []
    with tempfile.TemporaryDirectory() as tmp:
        root = build_tree(tmp)
        session = tree_session(root, str(pathlib.Path(root, "missing_dir", "out.json")))
        for status in (0, 1):
            code, out, err = isolated(f"from honest_mutation.report import finish_report; print(finish_report({session!r}, {capture(gate_status=status)!r}))")
            check(bad, f"status for gate {status}", (code, out.strip()), (0, "3"))
            lines = err.splitlines()
            prefix = "mutate: report not written: write_failed: "
            check(bad, f"notice for gate {status}", (len(lines), bool(lines) and lines[0].startswith(prefix) and len(lines[0]) > len(prefix)), (1, True))
    return bad
