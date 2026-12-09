# scenario: release_signals raises the recorded signal again after restoring the handlers
# inherits: hd=python/honest-mutation/honest-mutation.hd::release_signals -> feature=specs/features/honest-mutation.feature::release_signals raises the recorded signal again after restoring the handlers
"""release_signals raises the recorded signal again after restoring the handlers."""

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


def probe_release_signals_raises_again():
    bad = []
    got = child("""
trap = unit.catch_signals()
send(signal.SIGINT)
try:
    unit.release_signals(trap)
    send(0)
    print("returned")
except KeyboardInterrupt:
    print("interrupt", signal.getsignal(signal.SIGINT) is signal.default_int_handler)
""")
    check(bad, "SIGINT", got, (0, "interrupt True"))
    got = child("""
trap = unit.catch_signals()
send(signal.SIGTERM)
unit.release_signals(trap)
send(0)
print("survived")
""")
    check(bad, "SIGTERM", got, (-signal.SIGTERM, ""))
    return bad
