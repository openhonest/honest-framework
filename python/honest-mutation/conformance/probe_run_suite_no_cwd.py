# scenario: run_suite answers worker_exception without running the runner when the process has no working directory
# inherits: hd=python/honest-mutation/honest-mutation.hd::run_suite -> feature=specs/features/honest-mutation.feature::run_suite answers worker_exception without running the runner when the process has no working directory
"""run_suite answers worker_exception without running the runner when the process has no working directory."""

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
import honest_mutation.run as unit
suite = unit.prepare_worker(root, "fx", None, {})
job = {"position": 0, "fqmn": "honest_fx", "path": os.path.join(root, "honest_fx.py"), "source": ""}
if payload.get("nested_missing"):
    suite["tree"] = {"top": os.path.join(root, "missing-job-tree"), "runner_path": suite["runner_path"]}
if payload["delete"]:
    gone = tempfile.mkdtemp(dir=root)
    os.chdir(gone)
    os.rmdir(gone)
try:
    out = {"run": unit.run_suite(suite, job, 30, False)}
except BaseException as error:
    out = {"raised": type(error).__name__}
out["ran"] = os.path.exists(os.path.join(root, "ran"))
with open(result_path, "w") as handle:
    json.dump(out, handle, default=repr)
"""

RUNNER = """import errno, pathlib
pathlib.Path(@MARKER@).touch()
raise OSError(errno.ENOENT, "suite")
"""

from honest_mutation.run import run_suite  # noqa: E402,F401 - the real function, run in the child


def probe_run_suite_no_cwd():
    with tempfile.TemporaryDirectory() as tmp:
        root = os.path.realpath(tmp)
        runner = RUNNER.replace("@MARKER@", repr(os.path.join(root, "ran")))
        build_tree(root, {"honest-fx/conformance/run_conformance.py": runner})
        seen, done = child(root, CHILD, {"root": root, "delete": True}, root, {}, 60)
    if seen is None:
        return [f"child: {done}"]
    bad = []
    check(bad, "observed", seen, {"run": {"ending": "worker_exception", "errno": None}, "ran": False})
    with tempfile.TemporaryDirectory() as tmp:
        root = os.path.realpath(tmp)
        runner = RUNNER.replace("@MARKER@", repr(os.path.join(root, "ran")))
        build_tree(root, {"honest-fx/conformance/run_conformance.py": runner})
        seen, done = child(root, CHILD, {"root": root, "delete": False, "nested_missing": True}, root, {}, 60)
    if seen is None:
        return bad + [f"child: {done}"]
    check(bad, "an unusable nested job tree is an infrastructure failure",
          seen, {"run": {"ending": "worker_exception", "errno": None}, "ran": False})
    return bad
