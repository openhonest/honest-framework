# scenario: reap_worker lets a stopping worker exit and kills one that stays past 2 seconds
# inherits: hd=python/honest-mutation/honest-mutation.hd::reap_worker -> feature=specs/features/honest-mutation.feature::reap_worker lets a stopping worker exit and kills one that stays past 2 seconds
"""reap_worker lets a stopping worker exit and kills one that stays past 2 seconds."""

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
import json, os, sys, time
payload, result_path = json.loads(sys.argv[1]), sys.argv[2]
root = payload["root"]
import multiprocessing
import honest_mutation.run as unit
rows = []
for name, body in payload["bodies"]:
    with open(os.path.join(root, "honest-fx", "conformance", "run_conformance.py"), "w") as handle:
        handle.write(body)
    before = set(multiprocessing.active_children())
    process = unit.spawn_worker(root, "fx", 0, payload["bounds"], None, {})
    started = (set(multiprocessing.active_children()) - before).pop()
    unit.send_job(process, {"position": -1, "fqmn": "honest_fx", "path": os.path.join(root, "x.py"), "source": ""})
    for _ in range(400):
        sight = unit.read_worker(process, 0)
        if sight["has_result"] or not sight["alive"]:
            break
        time.sleep(0.05)
    began = time.monotonic()
    answer = unit.reap_worker(process)
    rows.append({"name": name, "answer": answer, "seconds": time.monotonic() - began, "exitcode": started.exitcode,
                 "closed": [v.closed for v in process.values() if hasattr(v, "closed")],
                 "cleanup": os.path.exists(os.path.join(root, name))})
with open(result_path, "w") as handle:
    json.dump(rows, handle)
"""

from honest_mutation.run import reap_worker  # noqa: E402,F401 - the real function, run in the child


def probe_reap_worker_stop_or_kill():
    with tempfile.TemporaryDirectory() as tmp:
        root = os.path.realpath(tmp)
        build_tree(root, {"honest-fx/conformance/run_conformance.py": ""})
        leaves = f"import atexit, pathlib\natexit.register(pathlib.Path({os.path.join(root, 'leaves')!r}).touch)\n"
        # A thread that is not a daemon keeps the interpreter from exiting, so its exit cleanup never runs.
        stays = (f"import atexit, pathlib, threading, time\natexit.register(pathlib.Path({os.path.join(root, 'stays')!r}).touch)\n"
                 "threading.Thread(target=time.sleep, args=(30,), daemon=False).start()\n")
        seen, done = child(root, CHILD, {"root": root, "bounds": BOUNDS, "bodies": [["leaves", leaves], ["stays", stays]]}, root, {}, 90)
    if seen is None:
        return [f"child: {done}"]
    bad = []
    first, second = seen
    check(bad, "first exits by itself with its cleanup", [first["exitcode"], first["cleanup"], first["answer"]], [0, True, True])
    check(bad, "second is killed, no cleanup", [second["exitcode"], second["cleanup"]], [-9, False])
    check(bad, "second waited about 2 seconds", 1.8 <= second["seconds"] < 8, True)
    check(bad, "pipes closed", [first["closed"], second["closed"]], [[True, True], [True, True]])
    return bad
