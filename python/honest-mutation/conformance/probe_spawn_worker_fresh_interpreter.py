# scenario: spawn_worker starts a fresh interpreter that inherits no state of the parent
# inherits: hd=python/honest-mutation/honest-mutation.hd::spawn_worker -> feature=specs/features/honest-mutation.feature::spawn_worker starts a fresh interpreter that inherits no state of the parent
"""spawn_worker starts a fresh interpreter that inherits no state of the parent."""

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


JOBS = r"""
import json, os, sys, time
payload, result_path = json.loads(sys.argv[1]), sys.argv[2]
root = payload["root"]
import multiprocessing
import honest_mutation.run as unit


def finish(out):
    with open(result_path, "w") as handle:
        json.dump(out, handle, default=repr)


def one_job(body, timeout_seconds):
    pathlib_path = os.path.join(root, "honest-fx", "conformance", "run_conformance.py")
    with open(pathlib_path, "w") as handle:
        # One runner for every job: jobs differ only in their source, as in a real run.
        handle.write("import honest_fx\n")
    process = unit.spawn_worker(root, "fx", 0, {**payload["bounds"], "timeout_seconds": timeout_seconds}, None, {})
    unit.send_job(process, {"position": -1, "fqmn": "honest_fx", "path": os.path.join(root, "x.py"), "source": body})
    for _ in range(400):
        sight = unit.read_worker(process, 0)
        if sight["has_result"] or not sight["alive"]:
            break
        time.sleep(0.05)
    unit.reap_worker(process)
    return sight["message"]
"""

SCRIPT = r"""
import colorsys
multiprocessing.set_start_method("fork", force=True)
colorsys.probe_sentinel = "parent"
seen_path = os.path.join(root, "seen.log")
body = f"import colorsys, json, os, sys\nwith open({seen_path!r}, 'a') as log:\n    log.write(json.dumps([getattr(colorsys, 'probe_sentinel', None), os.getpid(), sys.executable]) + '\\n')\n"
messages = [one_job(body, 30), one_job(body, 30)]
rows = [json.loads(line) for line in open(seen_path)] if os.path.exists(seen_path) else []
# Negative control: a forked child does see the parent's attribute.
receiving, sending = multiprocessing.Pipe(False)
forked = multiprocessing.get_context("fork").Process(target=lambda: sending.send(getattr(colorsys, "probe_sentinel", None)))
forked.start()
control = receiving.recv() if receiving.poll(10) else "no answer"
forked.join(10)
finish({"messages": messages, "rows": rows, "control": control, "parent": os.getpid(), "executable": sys.executable})
"""

from honest_mutation.run import spawn_worker  # noqa: E402,F401 - the real function, run in the child


def observed(script, extra):
    with tempfile.TemporaryDirectory() as tmp:
        root = os.path.realpath(tmp)
        build_tree(root, {"honest-fx/conformance/run_conformance.py": ""})
        seen, done = child(root, JOBS + script, {"root": root, "bounds": BOUNDS, **extra}, root, {}, 90)
        return (seen, None) if seen is not None else (None, f"child: {done}")


def probe_spawn_worker_fresh_interpreter():
    seen, fault = observed(SCRIPT, {})
    if fault:
        return [fault]
    bad = []
    check(bad, "control: a fork sees the attribute", seen["control"], "parent")
    check(bad, "both jobs ran", len(seen["rows"]), 2)
    check(bad, "no job sees the parent's attribute", [row[0] for row in seen["rows"]], [None, None])
    check(bad, "distinct processes", len({seen["parent"], *[row[1] for row in seen["rows"]]}), 3)
    check(bad, "sys.executable", [row[2] for row in seen["rows"]], [seen["executable"]] * 2)
    return bad
