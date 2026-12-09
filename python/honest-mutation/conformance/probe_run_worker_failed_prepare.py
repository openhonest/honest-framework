# scenario: run_worker ends without a message when preparation of the worker fails
# inherits: hd=python/honest-mutation/honest-mutation.hd::run_worker -> feature=specs/features/honest-mutation.feature::run_worker ends without a message when preparation of the worker fails
"""run_worker ends without a message when preparation of the worker fails."""

from _workspace import build_tree as copy_source_tree, child
from honest_mutation.run import read_replication_laws
import importlib.util
import json
import os
import pathlib
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent.parent
BOUNDS = {"timeout_seconds": 30, "deadline_seconds": 45, "memory_bytes": 536870912}


def check(bad, label, got, expect):
    if got != expect:
        bad.append(f"{label}: got {got!r}, expected {expect!r}")


def build_tree(root, files):
    copy_source_tree(root, {"pyproject.toml": "[tool.uv.workspace]\n", "uv.lock": "version = 1\n", **files})

    # Empty addresses are right only for a module that lists no replication law.
    for module in {path.split("/")[0].removeprefix("honest-") for path in files if path.startswith("honest-")}:
        assert read_replication_laws(root, module) == [], f"{module} is on the replication path"


CHILD = r"""
import json, os, sys
payload, result_path = json.loads(sys.argv[1]), sys.argv[2]
root = payload["root"]
import honest_mutation.run as unit
out = {}
import multiprocessing
tasks_in, tasks_out = multiprocessing.Pipe(False)
results_in, results_out = multiprocessing.Pipe(False)
tasks_out.send({"position": -1, "fqmn": "honest_fx", "path": "x", "source": ""})
tasks_out.send(None)
worker = multiprocessing.get_context("spawn").Process(target=unit.run_worker, args=(root, "fx", 30, tasks_in, results_out, None, {}))
worker.start()
worker.join(30)
out["ended"] = not worker.is_alive()
out["clean"] = worker.exitcode == 0
worker.kill()
out["message"] = results_in.poll(0.5)
try:
    out["message"] = out["message"] and results_in.recv() is not None
except EOFError:
    out["message"] = False
job = {"position": 4, "fqmn": "honest_fx", "path": "x", "source": ""}
schedule = {"pending": [], "idle": [], "busy": {0: {"job": job, "since": 0.0}}, "outcomes": {}, "reasons": {}, "laws": {}, "actions": [], "done": False}
sight = {"worker": 0, "alive": False, "has_result": False, "channel_failed": False, "message": None, "resident_bytes": None}
bounds = {"timeout_seconds": 30, "deadline_seconds": 45, "memory_bytes": 536870912}
out["outcome"] = unit.advance_schedule(schedule, [sight], [], 1.0, bounds)["outcomes"].get(4)
with open(result_path, "w") as handle:
    json.dump(out, handle, default=repr)
"""

from honest_mutation.run import run_worker  # noqa: E402,F401 - the real function, run in the child


def probe_run_worker_failed_prepare():
    bad = []
    with tempfile.TemporaryDirectory() as tmp:
        root = os.path.realpath(tmp)
        build_tree(root, {"honest-fx/conformance/other.py": ""})
        seen, done = child(root, CHILD, {"root": root}, root, {}, 60)
        if seen is None:
            return [f"child: {done}"]
        check(bad, "process ended", seen["ended"], True)
        check(bad, "ended as a failure", seen["clean"], False)
        check(bad, "a message was sent", seen["message"], False)
        check(bad, "parent outcome", seen["outcome"], {"observation": "undecided", "cause": "harness_fault"})
    with tempfile.TemporaryDirectory() as tmp:
        root = os.path.realpath(tmp)
        build_tree(root, {"honest-fx/conformance/run_conformance.py": ""})
        seen, done = child(root, CHILD, {"root": root}, root, {}, 60)
        if seen is None:
            return [*bad, f"control child: {done}"]
        check(bad, "control: a present runner sends a message", seen["message"], True)
    return bad
