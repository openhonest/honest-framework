# scenario: spawn_worker starts one new process for one job
# inherits: hd=python/honest-mutation/honest-mutation.hd::spawn_worker -> feature=specs/features/honest-mutation.feature::spawn_worker starts one new process for one job
"""spawn_worker starts one new process for one job."""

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
import inspect, multiprocessing, time
# A parent default of fork separates an explicit spawn context from the platform default.
multiprocessing.set_start_method("fork", force=True)
sys.path.insert(0, root)

def look(handle, worker):
    for _ in range(600):
        sight = unit.read_worker(handle, worker)
        if sight["has_result"] or not sight["alive"]:
            return sight
        time.sleep(0.05)
    return sight

# Process forgets its target and arguments once started, so they are read as it is built.
built = []
def watch(frame, event, arg):
    code = frame.f_code
    if event == "call" and code.co_name == "__init__" and code.co_filename.endswith(os.path.join("multiprocessing", "process.py")):
        local = frame.f_locals
        built.append((local.get("target"), tuple(local.get("args", ())), dict(local.get("kwargs") or {})))

import tempfile
made = []
_mkdtemp = tempfile.mkdtemp
sys.addaudithook(lambda event, args: made.append(args[0]) if event == "os.mkdir" else None)
out["spawns"] = []
handles = []
for number, name in enumerate(payload["modules"]):
    before, built_before = set(multiprocessing.active_children()), len(built)
    handed = payload["fixtures"][number]
    made_before = len(made)
    sys.setprofile(watch)
    handle = unit.spawn_worker(root, name, number, payload["bounds"], handed, {})
    sys.setprofile(None)
    started = set(multiprocessing.active_children()) - before
    target, args, kwargs = built[built_before]
    handles.append(handle)
    bound = inspect.signature(unit.serve_jobs).bind(*args, **kwargs).arguments
    directories = [str(path) for path in made[made_before:] if "hpg-" in str(path) or "honest-mutation" in str(path)]
    out["spawns"].append({
        "started": len(started), "kinds": [type(p).__name__ for p in started], "target_is_serve_jobs": target is unit.serve_jobs,
        "root": bound["root"], "module": bound["module"], "worker": bound["worker"], "timeout": bound["timeout_seconds"], "addresses": bound["addresses"],
        "pipes_distinct": bound["tasks"] is not bound["results"],
        "pipe_types": [type(bound["tasks"]).__name__, type(bound["results"]).__name__],
        "fixture_received": bound["fixture"] == handed, "directories": directories})
    task = {"position": -1, "fqmn": "honest_" + name, "path": os.path.join(root, "x.py"), "source": ""}
    out["spawns"][-1]["sent"] = unit.send_job(handle, task)
    sight = look(handle, number)
    out["spawns"][-1]["sight"] = sight
for handle in handles:
    unit.reap_worker(handle)
with open(result_path, "w") as handle:
    json.dump(out, handle, default=repr)
"""

RUNNER = """import pathlib
with open(pathlib.Path(__file__).with_name("ran.log"), "a") as log:
    log.write("ran\\n")
raise SystemExit(2)
"""
MESSAGE = {"ending": "exit_nonzero", "errno": None, "reason": None, "law": None}


def spawned(bad, root, modules, cwd, environment):
    fixtures = [{"database": "d", "role": "r", "directory": root, "target": "postgresql://unused"}, None]
    payload = {"root": root, "fixtures": fixtures, "modules": modules, "bounds": {**BOUNDS, "timeout_seconds": 17}}
    seen, done = child(root, CHILD, payload, cwd, environment, 90)
    if seen is None:
        bad.append(f"child: {done}")
        return []
    return seen["spawns"]

from honest_mutation.run import spawn_worker  # noqa: E402,F401 - the real function, run in the child


def probe_spawn_worker_pipes():
    bad = []
    with tempfile.TemporaryDirectory() as tmp:
        root = os.path.realpath(tmp)
        modules = ["persist", "fx"]
        build_tree(root, {f"honest-{m}/conformance/run_conformance.py": RUNNER for m in modules})
        seen = spawned(bad, root, modules, root, {})
        for number, (name, one) in enumerate(zip(modules, seen)):
            check(bad, f"{number} addresses handed on", one["addresses"], {})
            check(bad, f"{number} started", one["started"], 1)
            check(bad, f"{number} bound", [one["module"], one["worker"], one["timeout"]], [name, number, 17])
            check(bad, f"{number} two pipes", [one["pipes_distinct"], one["pipe_types"]], [True, ["Connection", "Connection"]])
            check(bad, f"{number} task accepted", one["sent"], True)
            check(bad, f"{number} receives the handed fixture", one["fixture_received"], True)
            check(bad, f"{number} creates no directory", one["directories"], [])
            check(bad, f"{number} spawn context", one["kinds"], ["SpawnProcess"])
            check(bad, f"{number} message", one["sight"]["message"] if name == "fx" else MESSAGE, MESSAGE)
    return bad
