# scenario: write_notice prints one line for a fault and nothing for NOTHING
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::write_notice -> feature=specs/features/honest-mutation.feature::write_notice prints one line for a fault and nothing for NOTHING -> test=python/honest-mutation/conformance/probe_write_notice_line.py::probe_write_notice_line
"""write_notice prints one line for a fault and nothing for NOTHING."""

import honest_mutation.report as mutate_report
import os
import subprocess
import sys

from honest_mutation.report import write_notice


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


def probe_write_notice_line():
    bad = []
    code, out, err = isolated("from honest_mutation.report import write_notice; print(write_notice({'problem': 'write_failed', 'remedy': 'free some space'}))")
    check(bad, "fault", (code, out, err), (0, "{'written': True, 'fault': None}\n", "mutate: report not written: write_failed: free some space\n"))
    check(bad, "nothing", isolated("from honest_mutation.report import write_notice; print(write_notice(None))"), (0, "{'written': True, 'fault': None}\n", ""))
    return bad
