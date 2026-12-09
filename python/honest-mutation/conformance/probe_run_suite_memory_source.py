# scenario: run_suite serves the job's source from memory
# inherits: hd=python/honest-mutation/honest-mutation.hd::run_suite -> feature=specs/features/honest-mutation.feature::run_suite serves the job's source from memory
"""run_suite serves the job's source from memory."""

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
import signal
for number in (signal.SIGINT, signal.SIGTERM):
    signal.signal(number, signal.SIG_DFL)
suite = unit.prepare_worker(root, "fx", None, {})
out["runs"] = []
for task in payload["tasks"]:
    try:
        out["runs"].append(unit.run_suite(suite, task, payload["timeout"], False))
    except BaseException as error:
        out["runs"].append({"raised": type(error).__name__})
out["handlers_restored"] = all(signal.getsignal(n) == signal.SIG_DFL for n in (signal.SIGINT, signal.SIGTERM))
sys.modules.pop("honest_fx", None)
sys.path.insert(0, os.path.join(root, "honest-fx", "src"))
import honest_fx
out["after"] = getattr(honest_fx, "ON_DISK", False)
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

from honest_mutation.run import run_suite  # noqa: E402,F401 - the real function, run in the child

_RUNNER = """import json, pathlib, sys
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "src"))
import honest_fx
(HERE / "seen.json").write_text(json.dumps([honest_fx.WHERE, honest_fx.__file__, honest_fx.__name__]))
"""
_DISK = "ON_DISK = True\nWHERE = 'disk'\n"
_FILES = {"honest-fx/src/honest_fx/__init__.py": _DISK, "honest-fx/conformance/run_conformance.py": _RUNNER}


def probe_run_suite_memory_source():
    bad = []
    for position in (0, 999):
        with tempfile.TemporaryDirectory() as tmp:
            root = os.path.realpath(tmp)
            build_tree(root, _FILES)
            path = f"{root}/honest-fx/src/honest_fx/__init__.py"
            task = {"position": position, "fqmn": "honest_fx", "path": path, "source": "WHERE = 'memory'\n"}
            seen, done = child(root, CHILD, {"root": root, "tasks": [task], "timeout": 30}, root, {}, 60)
            if seen is None:
                bad.append(f"child: {done}")
                continue
            log = pathlib.Path(root, "honest-fx/conformance/seen.json")
            check(bad, f"position {position} run", seen["runs"], [{"ending": "returned", "errno": None}])
            check(bad, "suite observed", json.loads(log.read_text()) if log.exists() else None, ["memory", path, "honest_fx"])
            check(bad, "file on disk", pathlib.Path(path).read_text(), _DISK)
    return bad
