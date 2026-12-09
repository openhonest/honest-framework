# scenario: catch_signals leaves an ignored signal ignored
# inherits: hd=python/honest-mutation/honest-mutation.hd::catch_signals -> feature=specs/features/honest-mutation.feature::catch_signals leaves an ignored signal ignored
"""catch_signals leaves an ignored signal ignored."""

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


def probe_catch_signals_ignored():
    bad = []
    for name in ("SIGINT", "SIGTERM"):
        got = child(f"""
signal.signal(signal.{name}, signal.SIG_IGN)
trap = unit.catch_signals()
send(signal.{name})
print(signal.getsignal(signal.{name}) == signal.SIG_IGN, unit.read_signal(trap))
""")
        check(bad, name, got, (0, "True None"))
    return bad
