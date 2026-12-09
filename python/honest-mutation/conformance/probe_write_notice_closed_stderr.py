# scenario: write_notice answers write_failed when stderr cannot be written
# inherits: hd=python/honest-mutation/honest-mutation-report.hd::write_notice -> feature=specs/features/honest-mutation.feature::write_notice answers write_failed when stderr cannot be written -> test=python/honest-mutation/conformance/probe_write_notice_closed_stderr.py::probe_write_notice_closed_stderr
"""write_notice answers write_failed when stderr cannot be written."""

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


def probe_write_notice_closed_stderr():
    bad = []
    code = """
from honest_mutation.report import write_notice
got = write_notice({'problem': 'input_unreadable', 'remedy': 'r'})
print(got['written'], got['fault']['problem'], flush=True)
"""
    here = os.pathsep.join(p for p in sys.path if p)
    env = {**os.environ, "PYTHONPATH": here, "PYTHONDONTWRITEBYTECODE": "1"}
    reading, writing = os.pipe()
    os.close(reading)
    try:
        done = subprocess.run([sys.executable, "-c", HANDOFF + code, *loaded_source()], stdout=subprocess.PIPE, stderr=writing, text=True, env=env, timeout=60)
    finally:
        os.close(writing)
    check(bad, "answer", done.stdout, "False write_failed\n")
    return bad
