# scenario: catch_signals installs one recording handler for SIGINT and SIGTERM
# inherits: hd=python/honest-mutation/honest-mutation.hd::catch_signals -> feature=specs/features/honest-mutation.feature::catch_signals installs one recording handler for SIGINT and SIGTERM
"""catch_signals installs one recording handler for SIGINT and SIGTERM."""

import os
import signal
import subprocess
import sys

import honest_mutation.run as unit

PRELUDE = """
import json, os, signal
signal.signal(signal.SIGINT, signal.default_int_handler)
import honest_mutation.run as unit
def send(number):
    os.kill(os.getpid(), number)
    for _ in range(1000):
        pass
"""


def child(body):
    env = {**os.environ, "PYTHONPATH": os.pathsep.join([os.path.dirname(unit.__file__), *filter(None, sys.path)]),
           "PYTHONDONTWRITEBYTECODE": "1"}
    done = subprocess.run([sys.executable, "-c", PRELUDE + body], env=env, text=True, capture_output=True, timeout=30)
    return done.returncode, done.stdout.strip(), done.stderr.strip()[-200:]


def check(bad, label, got, expect):
    if got[:2] != expect:
        bad.append(f"{label}: got {got!r}, expected {expect!r}")


def probe_catch_signals_records():
    bad = []
    got = child("""
trap = unit.catch_signals()
handlers = [signal.getsignal(n) for n in (signal.SIGINT, signal.SIGTERM)]
send(signal.SIGINT)
send(signal.SIGTERM)
print(handlers[0] is handlers[1], unit.read_signal(trap) == signal.SIGINT)
""")
    check(bad, "one handler, first number, process continues", got, (0, "True True"))
    return bad
