# scenario: print_refusal does not raise when stderr cannot be written
# inherits: hd=python/honest-mutation/honest-mutation.hd::print_refusal -> feature=specs/features/honest-mutation.feature::print_refusal does not raise when stderr cannot be written
"""print_refusal does not raise when stderr cannot be written."""

import os
import pathlib
import subprocess
import sys

import honest_mutation.run as mutate_report_run
from honest_mutation.run import print_refusal  # noqa: F401 - the real function, run in the child


def check(bad, label, got, expect):
    if got != expect:
        bad.append(f"{label}: got {got!r}, expected {expect!r}")

# The real streams need a child process, which is handed the source this process loaded.
HANDOFF = """
import sys, types
_loaded = types.ModuleType("honest_mutation.run")
_loaded.__file__ = sys.argv.pop(2)
sys.modules[_loaded.__name__] = _loaded
exec(compile(sys.argv.pop(1), _loaded.__file__, "exec"), _loaded.__dict__)
"""


def child(code, stderr):
    spec = mutate_report_run.__spec__
    env = {**os.environ, "PYTHONPATH": os.pathsep.join(p for p in sys.path if p), "PYTHONDONTWRITEBYTECODE": "1"}
    return subprocess.run([sys.executable, "-c", HANDOFF + code, spec.loader.get_source(spec.name), mutate_report_run.__file__],
                          stdout=subprocess.PIPE, stderr=stderr, text=True, env=env, timeout=60)


def probe_print_refusal_closed_stderr():
    bad = []
    code = """
from honest_mutation.run import print_refusal
try:
    got = print_refusal({'problem': 'bad_option', 'remedy': 'r'})
    sys.stdout.write("answer " + repr(got))
except BaseException as error:
    sys.stdout.write("raised " + type(error).__name__)
sys.stdout.flush()
import os
os._exit(0)
"""
    reading, writing = os.pipe()
    os.close(reading)
    try:
        done = child(code, writing)
    finally:
        os.close(writing)
    check(bad, "answer", done.stdout, "answer None")
    return bad
