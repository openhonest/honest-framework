# scenario: controller_copy names the launcher copy that holds a file
# inherits: hd=python/honest-mutation/honest-mutation.hd::controller_copy -> feature=specs/features/honest-mutation.feature::controller_copy names the launcher copy that holds a file
"""controller_copy names the launcher copy that holds a file."""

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


def probe_controller_copy_names_the_launcher_copy_that_holds_a_f():
    bad = canonical()
    with tempfile.TemporaryDirectory() as tmp:
        inside = pathlib.Path(tmp, "honest-mutation-controller-x/src/honest_mutation/run.py"); inside.parent.mkdir(parents=True); inside.write_text("")
        other = pathlib.Path(tmp, "plain/src/honest_mutation/run.py"); other.parent.mkdir(parents=True); other.write_text("")
        check(bad, "copy", unit.controller_copy(str(inside)), str(pathlib.Path(tmp, "honest-mutation-controller-x").resolve()))
        check(bad, "ordinary", unit.controller_copy(str(other)), None)
    return bad
