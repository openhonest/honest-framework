# scenario: read_runtime returns the interpreter identity
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::read_runtime -> feature=specs/features/honest-mutation.feature::read_runtime returns the interpreter identity -> test=python/honest-mutation/conformance/probe_read_runtime_identity.py::probe_read_runtime_identity
"""read_runtime returns the interpreter identity."""

import honest_mutation.report as mutate_report
import os
import subprocess
import sys

from honest_mutation.report import read_runtime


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


def probe_read_runtime_identity():
    bad = []
    expected = {"implementation": sys.implementation.name, "version": "%d.%d.%d" % sys.version_info[:3]}
    check(bad, "runtime", read_runtime(), expected)
    code, out, err = isolated(
        "import os\n"
        "os.environ.update({'PYTHON_VERSION': '0.0.0', 'PYTHON_IMPLEMENTATION': 'fake'})\n"
        "from honest_mutation.report import read_runtime\n"
        "print(read_runtime()['version'], read_runtime()['implementation'])\n")
    check(bad, "under false environment", (code, out.split()), (0, [expected["version"], expected["implementation"]]))
    return bad
