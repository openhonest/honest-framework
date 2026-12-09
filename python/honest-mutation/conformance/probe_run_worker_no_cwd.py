# scenario: run_worker reports a job process with no working directory as worker_exception
# inherits: hd=python/honest-mutation/honest-mutation.hd::run_worker -> feature=specs/features/honest-mutation.feature::run_worker reports a job process with no working directory as worker_exception
"""run_worker reports a job process with no working directory as worker_exception."""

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
import json, os, sys, tempfile
payload, result_path = json.loads(sys.argv[1]), sys.argv[2]
root = payload["root"]
import multiprocessing
import honest_mutation.run as unit

def delete_after_prepare(frame, event, arg):
    if event == "return" and frame.f_code.co_name == "prepare_worker":
        gone = tempfile.mkdtemp(dir=root)
        os.chdir(gone)
        os.rmdir(gone)

tasks_in, tasks_out = multiprocessing.Pipe(False)
results_in, results_out = multiprocessing.Pipe(False)
job = {"position": 4, "fqmn": "honest_fx", "path": os.path.join(root, "honest_fx.py"), "source": ""}
tasks_out.send(job)
tasks_out.send(None)
if payload["delete"]:
    sys.setprofile(delete_after_prepare)
unit.run_worker(root, "fx", 30, tasks_in, results_out, None, {})
sys.setprofile(None)
os.chdir(root)
messages = []
while results_in.poll(0.2):
    messages.append(results_in.recv())
schedule = {"pending": [], "idle": [], "busy": {0: {"job": job, "since": 0.0}}, "outcomes": {}, "reasons": {}, "laws": {}, "actions": [], "done": False}
sight = {"worker": 0, "alive": True, "has_result": bool(messages), "channel_failed": False, "message": messages[0] if messages else None, "resident_bytes": None}
judged = unit.advance_schedule(schedule, [sight], [], 1.0, payload["bounds"])
with open(result_path, "w") as handle:
    json.dump({"endings": [m["ending"] for m in messages], "outcome": judged["outcomes"].get(4), "ran": os.path.exists(os.path.join(root, "ran"))}, handle)
"""

from honest_mutation.run import run_worker  # noqa: E402,F401 - the real function, run in the child


def probe_run_worker_no_cwd():
    bad = []
    for delete, expect in ((True, {"endings": ["worker_exception"], "outcome": {"observation": "undecided", "cause": "harness_fault"}, "ran": False}),
                           (False, {"endings": ["returned"], "outcome": {"observation": "survived", "cause": None}, "ran": True})):
        with tempfile.TemporaryDirectory() as tmp:
            root = os.path.realpath(tmp)
            build_tree(root, {"honest-fx/conformance/run_conformance.py": f"import pathlib\npathlib.Path({os.path.join(root, 'ran')!r}).touch()\n"})
            seen, done = child(root, CHILD, {"root": root, "delete": delete, "bounds": BOUNDS}, root, {}, 60)
        if seen is None:
            bad.append(f"delete={delete} child: {done}")
        else:
            check(bad, f"delete={delete}", seen, expect)
    return bad
