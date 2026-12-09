# scenario: print_refusal writes the one diagnostic of an invalid request to stderr
# inherits: hd=python/honest-mutation/honest-mutation.hd::print_refusal -> feature=specs/features/honest-mutation.feature::print_refusal writes the one diagnostic of an invalid request to stderr
"""print_refusal writes the one diagnostic of an invalid request to stderr."""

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

_CASES = [
    {"fault": {"problem": "bad_option", "remedy": "first remedy"}, "line": "mutate: report not written: bad_option: first remedy\n"},
    {"fault": {"problem": "selector_count", "remedy": "second remedy"}, "line": "mutate: report not written: selector_count: second remedy\n"},
]


def probe_print_refusal_line():
    bad = []
    for case in _CASES:
        code = f"""
from honest_mutation.run import print_refusal
got = print_refusal({case['fault']!r})
sys.stdout.write("answer " + repr(got))
"""
        done = child(code, subprocess.PIPE)
        label = case["fault"]["problem"]
        check(bad, f"{label} stderr", done.stderr, case["line"])
        # The child writes the answer itself, so anything else on stdout came from the unit.
        check(bad, f"{label} stdout and answer", done.stdout, "answer None")
    return bad
