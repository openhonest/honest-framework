# scenario: release_signals restores the previous handlers when no signal was recorded
# inherits: hd=python/honest-mutation/honest-mutation.hd::release_signals -> feature=specs/features/honest-mutation.feature::release_signals restores the previous handlers when no signal was recorded
"""release_signals restores the previous handlers when no signal was recorded."""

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


def probe_release_signals_quiet():
    bad = []
    got = child("""
def mine(number, frame):
    print("raised", number)
for n in (signal.SIGINT, signal.SIGTERM):
    signal.signal(n, mine)
trap = unit.catch_signals()
answer = unit.release_signals(trap)
print(answer, signal.getsignal(signal.SIGINT) is mine, signal.getsignal(signal.SIGTERM) is mine)
""")
    check(bad, "restored and quiet", got, (0, "None True True"))
    return bad
