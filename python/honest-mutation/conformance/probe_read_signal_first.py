# scenario: read_signal answers the first supported signal without clearing it
# inherits: hd=python/honest-mutation/honest-mutation.hd::read_signal -> feature=specs/features/honest-mutation.feature::read_signal answers the first supported signal without clearing it
"""read_signal answers the first supported signal without clearing it."""

import os
import signal
import subprocess
import sys

import honest_mutation.run as unit

PRELUDE = """
import json, os, signal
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


def probe_read_signal_first():
    bad = []
    got = child("""
trap = unit.catch_signals()
before = unit.read_signal(trap)
send(signal.SIGTERM)
send(signal.SIGINT)
print(before, unit.read_signal(trap) == signal.SIGTERM, unit.read_signal(trap) == signal.SIGTERM)
""")
    check(bad, "nothing, then SIGTERM twice", got, (0, "None True True"))
    return bad
