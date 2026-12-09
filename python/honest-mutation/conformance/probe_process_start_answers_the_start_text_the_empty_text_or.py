# scenario: process_start answers the start text, the empty text, or NOTHING
# inherits: hd=python/honest-mutation/honest-mutation.hd::process_start -> feature=specs/features/honest-mutation.feature::process_start answers the start text, the empty text, or NOTHING
"""process_start answers the start text, the empty text, or NOTHING."""

import json, os, pathlib, signal, subprocess, sys, tempfile
import honest_mutation.run as unit
from _support import canonical

def check(bad, label, got, expect):
    if got != expect:
        bad.append(f"{label}: got {got!r}, expected {expect!r}")

def ended():
    child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
    start = unit.process_start(child.pid)
    child.kill(); child.wait()
    return child.pid, start


def probe_process_start_answers_the_start_text_the_empty_text_or():
    bad = canonical()
    mine = unit.process_start(os.getpid())
    check(bad, "this process", bool(mine) and isinstance(mine, str), True)
    pid, start = ended()
    check(bad, "the recorded start was text", bool(start), True)
    check(bad, "an ended process", unit.process_start(pid), "")
    real = subprocess.run
    def refuse(*a, **k):
        raise OSError("no ps")
    subprocess.run = refuse
    try:
        check(bad, "ps cannot be run", unit.process_start(os.getpid()), None)
    finally:
        subprocess.run = real
    return bad
