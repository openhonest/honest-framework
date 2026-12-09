# scenario: reap_worker disposes of one process and touches no fixture
# inherits: hd=python/honest-mutation/honest-mutation.hd::reap_worker -> feature=specs/features/honest-mutation.feature::reap_worker disposes of one process and touches no fixture -> test=python/honest-mutation/conformance/probe_reap_worker_disposes_of_one_process_and_touches_no_fixture.py::probe_reap_worker_disposes_of_one_process_and_touches_no_fixture
"""reap_worker disposes of one process and touches no fixture."""

import multiprocessing
import pathlib
import tempfile

import honest_mutation.run as unit


def check(bad, label, got, expect):
    if got != expect:
        bad.append(f"{label}: got {got!r}, expected {expect!r}")


class Stand:
    """A worker process that records what it is asked."""
    def __init__(self, alive_after_join=False, join_raises=False):
        self.calls, self.alive_after_join, self.join_raises = [], alive_after_join, join_raises

    def join(self, timeout=None):
        self.calls.append(("join", timeout))
        if self.join_raises:
            raise OSError("join refused")

    def is_alive(self):
        return self.alive_after_join and ("kill", None) not in self.calls

    def kill(self):
        self.calls.append(("kill", None))


def pipes():
    tasks_in, tasks_out = multiprocessing.Pipe()
    results_in, results_out = multiprocessing.Pipe()
    return tasks_in, tasks_out, results_in, results_out


def probe_reap_worker_disposes_of_one_process_and_touches_no_fixture():
    bad = []
    with tempfile.TemporaryDirectory() as tmp:
        directory = pathlib.Path(tmp, "job-00000001")
        directory.mkdir()
        (directory / "data").write_text("kept")
        fixture = {"directory": str(directory), "database": "d", "role": "r"}
        tasks, task_end, results, result_end = pipes()
        worker = Stand()
        got = unit.reap_worker({"process": worker, "tasks": tasks, "results": results, "fixture": fixture})
        check(bad, "answers true", got, True)
        check(bad, "the worker was told to stop", task_end.recv(), None)
        check(bad, "the worker was joined with a bound and not killed", worker.calls, [("join", 2)])
        check(bad, "both pipes are closed", (tasks.closed, results.closed), (True, True))
        check(bad, "the fixture and its directory are untouched", (fixture, (directory / "data").read_text()), ({"directory": str(directory), "database": "d", "role": "r"}, "kept"))
        tasks, task_end, results, result_end = pipes()
        stubborn = Stand(alive_after_join=True)
        check(bad, "a worker still alive after the bound", unit.reap_worker({"process": stubborn, "tasks": tasks, "results": results}), True)
        check(bad, "is killed, then joined without a bound", stubborn.calls, [("join", 2), ("kill", None), ("join", None)])
        tasks, task_end, results, result_end = pipes()
        tasks.close()
        check(bad, "a worker already gone needs no stop message", unit.reap_worker({"process": Stand(), "tasks": tasks, "results": results}), True)
        tasks, task_end, results, result_end = pipes()
        failing = Stand(join_raises=True)
        try:
            got = unit.reap_worker({"process": failing, "tasks": tasks, "results": results, "fixture": fixture})
        except Exception as error:
            bad.append(f"a failed disposal raised {error!r}")
            got = None
        check(bad, "a failed disposal answers false", got, False)
        check(bad, "and still touches no fixture", (directory / "data").read_text(), "kept")
    return bad
