# scenario: read_owner answers this process and its start
# inherits: hd=python/honest-mutation/honest-mutation.hd::read_owner -> feature=specs/features/honest-mutation.feature::read_owner answers this process and its start
"""read_owner answers this process and its start."""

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


def probe_read_owner_answers_this_process_and_its_start():
    bad = canonical()
    check(bad, "owner", unit.read_owner(), {"pid": os.getpid(), "start": unit.process_start(os.getpid())})
    return bad
