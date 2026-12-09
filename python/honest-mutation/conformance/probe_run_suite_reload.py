# scenario: run_suite discards loaded target and conformance modules before the runner
# inherits: hd=python/honest-mutation/honest-mutation.hd::run_suite -> feature=specs/features/honest-mutation.feature::run_suite discards loaded target and conformance modules before the runner
"""run_suite discards loaded target and conformance modules before the runner."""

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
suite = unit.prepare_worker(root, "fx", None, {})
sys.path[:0] = [os.path.join(root, "honest-fx", "src"), os.path.join(root, "honest-fx", "conformance")]
import honest_fx, helper
# Control: before the run, both loaded modules answer from the file on disk.
before = [honest_fx.behave(), helper.behave()]
job = {"position": 0, "fqmn": "honest_fx", "path": honest_fx.__file__, "source": "def behave():\n    return 'job'\n"}
run = unit.run_suite(suite, job, 30, False)
with open(result_path, "w") as handle:
    json.dump({"before": before, "run": run}, handle)
"""

RUNNER = """import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import helper
sys.exit(0 if helper.behave() == "job" else 2)
"""
FILES = {"honest-fx/src/honest_fx/__init__.py": "def behave():\n    return 'disk'\n",
         "honest-fx/conformance/helper.py": "from honest_fx import behave\n",
         "honest-fx/conformance/run_conformance.py": RUNNER}

from honest_mutation.run import run_suite  # noqa: E402,F401 - the real function, run in the child


def probe_run_suite_reload():
    with tempfile.TemporaryDirectory() as tmp:
        root = os.path.realpath(tmp)
        build_tree(root, FILES)
        seen, done = child(root, CHILD, {"root": root}, root, {}, 60)
    if seen is None:
        return [f"child: {done}"]
    bad = []
    check(bad, "control: loaded modules answer from disk", seen["before"], ["disk", "disk"])
    check(bad, "the suite observes the job source", seen["run"], {"ending": "exit_zero", "errno": None})
    return bad
