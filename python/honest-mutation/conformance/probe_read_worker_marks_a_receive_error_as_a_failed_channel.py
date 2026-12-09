# scenario: read_worker marks a receive error as a failed channel
# inherits: hd=python/honest-mutation/honest-mutation.hd::read_worker -> feature=specs/features/honest-mutation.feature::read_worker marks a receive error as a failed channel -> test=python/honest-mutation/conformance/probe_read_worker_marks_a_receive_error_as_a_failed_channel.py::probe_read_worker_marks_a_receive_error_as_a_failed_channel
"""read_worker marks a receive error as a failed channel."""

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


class Refusing:
    def poll(self):
        return True

    def recv(self):
        raise OSError("receive refused")


def probe_read_worker_marks_a_receive_error_as_a_failed_channel():
    bad = []
    results, sending = multiprocessing.Pipe(duplex=False)
    sending.close()
    for label, channel in (("sender gone", results), ("receive raises OSError", Refusing())):
        try:
            sight = unit.read_worker({"process": Live(), "results": channel}, 2)
        except Exception as error:
            bad.append(f"{label}: raised {error!r}")
            continue
        check(bad, label, (sight["worker"], sight["has_result"], sight["channel_failed"], sight["message"]), (2, False, True, None))
    results.close()
    return bad
