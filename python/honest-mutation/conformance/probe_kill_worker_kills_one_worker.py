# scenario: kill_worker kills one worker
# inherits: hd=python/honest-mutation/honest-mutation.hd::kill_worker -> feature=specs/features/honest-mutation.feature::kill_worker kills one worker -> test=python/honest-mutation/conformance/probe_kill_worker_kills_one_worker.py::probe_kill_worker_kills_one_worker
"""kill_worker kills one worker."""

import subprocess
import sys

import honest_mutation.run as unit


def check(bad, label, got, expect):
    if got != expect:
        bad.append(f"{label}: got {got!r}, expected {expect!r}")


def probe_kill_worker_kills_one_worker():
    bad = []
    program = [sys.executable, "-c", "import time; time.sleep(60)"]
    first, second = subprocess.Popen(program), subprocess.Popen(program)
    try:
        check(bad, "both alive before", (first.poll(), second.poll()), (None, None))
        check(bad, "answer", unit.kill_worker({"process": first}), None)
        check(bad, "the named worker was killed", first.wait(timeout=20), -9)
        check(bad, "the other was not", second.poll(), None)
    finally:
        for process in (first, second):
            process.kill()
            process.wait(timeout=20)
    return bad
