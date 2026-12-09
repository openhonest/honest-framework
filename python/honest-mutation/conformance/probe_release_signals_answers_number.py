# scenario: release_signals answers the number when the restored handler returns
# inherits: hd=python/honest-mutation/honest-mutation.hd::release_signals -> feature=specs/features/honest-mutation.feature::release_signals answers the number when the restored handler returns
"""release_signals answers the number when the restored handler returns."""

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


def probe_release_signals_answers_number():
    bad = []
    for number in (signal.SIGINT, signal.SIGTERM):
        got = child(f"""
seen = []
mine = lambda got, frame: seen.append(got)
signal.signal({int(number)}, mine)
trap = unit.catch_signals()
send({int(number)})
early = list(seen)
answer = unit.release_signals(trap)
send(0)
print(early, signal.getsignal({int(number)}) is mine, [int(n) for n in seen], answer)
""")
        check(bad, number.name, got, (0, f"[] True [{int(number)}] {int(number)}"))
    return bad
