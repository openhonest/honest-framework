# scenario: finish_report keeps the legacy gate status when no report was requested
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::finish_report -> feature=specs/features/honest-mutation.feature::finish_report keeps the legacy gate status when no report was requested -> test=python/honest-mutation/conformance/probe_finish_report_not_requested.py::probe_finish_report_not_requested
"""finish_report keeps the legacy gate status when no report was requested."""

import contextlib
import honest_mutation.report as mutate_report
import os
import subprocess
import sys
import tempfile

from honest_mutation.report import finish_report


def check(bad, label, got, expect):
    if got != expect:
        bad.append(f"{label}: got {got!r}, expected {expect!r}")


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


def probe_finish_report_not_requested():
    bad = []
    for status in (0, 1):
        session = {"request": {"requested": False, "path": None, "selectors": ["check"], "fault": None}, "root": "/nonexistent", "bounds": {"timeout_seconds": 1, "deadline_seconds": 2, "memory_bytes": 3}, "frozen": None, "fault": None}
        cap = {"baseline": "passed", "changes": [], "gate_status": status, "stopped": None, "unparsed": []}
        with tempfile.TemporaryDirectory() as tmp, contextlib.chdir(tmp):
            code, out, err = isolated(f"from honest_mutation.report import finish_report; print(finish_report({session!r}, {cap!r}))")
            check(bad, f"status {status}", (code, out.strip()), (0, str(status)))
            check(bad, f"stderr {status}", err, "")
            check(bad, f"files written {status}", os.listdir(tmp), [])
    return bad
