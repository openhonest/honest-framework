# scenario: publish_report calls nothing else when no report was requested
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::publish_report -> feature=specs/features/honest-mutation.feature::publish_report calls nothing else when no report was requested -> test=python/honest-mutation/conformance/probe_publish_report_not_requested.py::probe_publish_report_not_requested
"""publish_report calls nothing else when no report was requested."""

import honest_mutation.report as mutate_report
import os
import pathlib
import subprocess
import sys
import tempfile

from honest_mutation.report import publish_report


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


def probe_publish_report_not_requested():
    bad = []
    with tempfile.TemporaryDirectory() as tmp:
        root = build_tree(tmp)
        session = {"request": {"requested": False, "path": None, "selectors": ["check"], "fault": None}, "root": root, "bounds": BOUNDS, "frozen": None, "fault": None}
        code, out, err = isolated(
            "import os, sys\n"
            "from honest_mutation.report import publish_report\n"
            "seen = []\n"
            f"base = os.path.realpath({root!r}) + os.sep\n"
            "sys.addaudithook(lambda e, a: seen.append(e) if e == 'open' and isinstance(a[0], str) and os.path.realpath(a[0]).startswith(base) else None)\n"
            f"print(publish_report({session!r}, {capture(gate_status=1)!r}), len(seen))\n")
        check(bad, "status and opens", (code, out.strip()), (0, "1 0"))
        check(bad, "stderr", err, "")
    return bad
