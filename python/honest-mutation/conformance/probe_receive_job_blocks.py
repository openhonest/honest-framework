# scenario: receive_job blocks for the one task of its process
# inherits: hd=python/honest-mutation/honest-mutation.hd::receive_job -> feature=specs/features/honest-mutation.feature::receive_job blocks for the one task of its process
"""receive_job blocks for the one task of its process."""

def check(bad, label, got, expect):
    if got != expect:
        bad.append(f"{label}: got {got!r}, expected {expect!r}")


import multiprocessing
import threading
import time

from honest_mutation.run import receive_job

_JOB = {"position": 0, "fqmn": "honest_fx", "path": "/x/__init__.py", "source": "A = 1\n"}


def probe_receive_job_blocks():
    bad = []
    for task in (_JOB, None):
        receiving, sending = multiprocessing.Pipe(False)
        timer = threading.Timer(0.5, sending.send, [task])
        started = time.monotonic()
        timer.start()
        got = receive_job(receiving)
        waited = time.monotonic() - started
        timer.join()
        check(bad, f"task {task and task['position']}", got, task)
        check(bad, "waited for the delivery", waited >= 0.4, True)
    return bad
