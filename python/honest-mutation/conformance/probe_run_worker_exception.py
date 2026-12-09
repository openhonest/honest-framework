# scenario: run_worker reports an exception outside the suite as worker_exception
# inherits: hd=python/honest-mutation/honest-mutation.hd::run_worker -> feature=specs/features/honest-mutation.feature::run_worker reports an exception outside the suite as worker_exception
"""run_worker reports an exception outside the suite as worker_exception."""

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
prepared = []
sys.setprofile(lambda frame, event, arg: prepared.append(1) if event == "call" and frame.f_code.co_name == "prepare_worker" else None)
for task in payload["tasks"]:
    tasks_out.send(task)
tasks_out.send(None)
try:
    if payload["door"] == "serve_jobs":
        out["returned"] = unit.serve_jobs(root, "fx", 0, 30, tasks_in, results_out, payload["fixture_dir"], {}, None)
    else:
        out["returned"] = unit.run_worker(root, "fx", 30, tasks_in, results_out, payload["fixture_dir"], {})
    out["raised"] = None
except BaseException as error:
    out["raised"] = type(error).__name__
sys.setprofile(None)
out["prepared"] = len(prepared)
out["messages"] = []
while results_in.poll(0.2):
    out["messages"].append(results_in.recv())
with open(result_path, "w") as handle:
    json.dump(out, handle, default=repr)
"""

RUNNER = """import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "src"))
import honest_fx
honest_fx.behave()
"""
FILES = {"honest-fx/src/honest_fx/__init__.py": "def behave():\n    raise ValueError('disk source')\n",
         "honest-fx/conformance/run_conformance.py": RUNNER}


def job(root, position, body):
    return {"position": position, "fqmn": "honest_fx", "path": f"{root}/honest-fx/src/honest_fx/__init__.py",
            "source": "def behave():\n" + "".join(f"    {line}\n" for line in body.split("; "))}


def run_child(bad, files, payload_of, environment):
    with tempfile.TemporaryDirectory() as tmp:
        root = os.path.realpath(tmp)
        build_tree(root, files)
        seen, done = child(root, CHILD, {"root": root, **payload_of(root)}, root, environment, 60)
        if seen is None:
            bad.append(f"child: {done}")
        return seen

from honest_mutation.run import run_worker  # noqa: E402,F401 - the real function, run in the child


def tasks(root, kind):
    unprepared = {key: value for key, value in job(root, 0, "return None").items() if key != "source"}
    failing = {"job without a source": unprepared, "unclassified BaseException": job(root, 0, "raise KeyboardInterrupt"),
               "restore fault": job(root, 0, "import signal; signal.signal = None")}[kind]
    return [failing]


def probe_run_worker_exception():
    bad = []
    for kind in ("job without a source", "unclassified BaseException", "restore fault"):
        seen = run_child(bad, FILES, lambda root: {"door": "run_worker", "fixture_dir": None, "tasks": tasks(root, kind)}, {})
        if seen:
            check(bad, f"{kind} raised", seen["raised"], None)
            check(bad, f"{kind} endings", [m["ending"] for m in seen["messages"]], ["worker_exception"])
    return bad
