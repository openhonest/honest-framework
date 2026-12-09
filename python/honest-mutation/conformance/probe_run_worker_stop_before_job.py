# scenario: run_worker returns without a message when told to stop before a job
# inherits: hd=python/honest-mutation/honest-mutation.hd::run_worker -> feature=specs/features/honest-mutation.feature::run_worker returns without a message when told to stop before a job
"""run_worker returns without a message when told to stop before a job."""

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
import multiprocessing, types
import honest_mutation.run as unit
tasks_in, tasks_out = multiprocessing.Pipe(False)
results_in, results_out = multiprocessing.Pipe(False)
source = "def behave():\n    " + payload["body"] + "\n" if payload.get("body") else None
tasks_out.send(None if source is None else {"position": 0, "fqmn": "honest_fx", "path": root + "/honest-fx/src/honest_fx/__init__.py", "source": source})
fixture = {"database": "d", "role": "r", "directory": root, "target": "postgresql://unused"} if payload["fixture"] else None
calls = []
if payload.get("preload"):
    module = types.ModuleType("postgres_fixture")
    module._drop_targets = lambda: calls.append(1)
    sys.modules["postgres_fixture"] = module
out = {"raised": None}
try:
    out["returned"] = unit.run_worker(root, "fx", 30, tasks_in, results_out, fixture, {})
except BaseException as error:
    out["raised"] = type(error).__name__
out["messages"] = []
while results_in.poll(0.2):
    out["messages"].append(results_in.recv())
out["calls"] = len(calls) + (os.path.getsize(root + "/calls") if os.path.exists(root + "/calls") else 0)
out["ran"] = os.path.exists(root + "/ran")
with open(result_path, "w") as handle:
    json.dump(out, handle, default=repr)
"""

from honest_mutation.run import run_worker  # noqa: E402,F401 - the real function, run in the child


def observe(bad, files, payload):
    with tempfile.TemporaryDirectory() as tmp:
        root = os.path.realpath(tmp)
        build_tree(root, {path: text.replace('@ROOT@', root) for path, text in files.items()})
        seen, done = child(root, CHILD, {'root': root, **payload}, root, {}, 60)
    if seen is None:
        bad.append(f'child: {done}')
    return seen


FILES = {'honest-fx/conformance/run_conformance.py': 'import pathlib\npathlib.Path("@ROOT@/ran").touch()\n'}


def probe_run_worker_stop_before_job():
    bad = []
    for fixture in (True, False):
        seen = observe(bad, FILES, {"fixture": fixture, "preload": True})
        if seen:
            check(bad, f"fixture {fixture}", seen, {"raised": None, "returned": None, "messages": [], "calls": 0, "ran": False})
    return bad
