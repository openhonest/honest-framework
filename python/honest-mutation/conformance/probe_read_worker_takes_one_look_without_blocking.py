# scenario: read_worker takes one look at a worker without blocking
# inherits: hd=python/honest-mutation/honest-mutation.hd::read_worker -> feature=specs/features/honest-mutation.feature::read_worker takes one look at a worker without blocking -> test=python/honest-mutation/conformance/probe_read_worker_takes_one_look_without_blocking.py::probe_read_worker_takes_one_look_without_blocking
"""read_worker takes one look at a worker without blocking."""

import multiprocessing
import os
import time

import honest_mutation.run as unit


def check(bad, label, got, expect):
    if got != expect:
        bad.append(f"{label}: got {got!r}, expected {expect!r}")


class Live:
    pid = os.getpid()

    def is_alive(self):
        return True


def probe_read_worker_takes_one_look_without_blocking():
    bad = []
    results, sending = multiprocessing.Pipe(duplex=False)
    started = time.monotonic()
    sight = unit.read_worker({"process": Live(), "results": results}, 4)
    elapsed = time.monotonic() - started
    check(bad, "returned at once", elapsed < 2.0, True)
    check(bad, "worker, liveness, result, channel and message", {k: sight[k] for k in ("worker", "alive", "has_result", "channel_failed", "message")},
          {"worker": 4, "alive": True, "has_result": False, "channel_failed": False, "message": None})
    check(bad, "a live worker with nothing waiting reports its resident size", type(sight["resident_bytes"]), int)
    check(bad, "the result pipe still holds nothing", results.poll(), False)
    sending.close()
    results.close()
    return bad
