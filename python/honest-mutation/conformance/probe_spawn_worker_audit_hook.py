# scenario: spawn_worker keeps an earlier job's audit hook out of the next job
# inherits: hd=python/honest-mutation/honest-mutation.hd::spawn_worker -> feature=specs/features/honest-mutation.feature::spawn_worker keeps an earlier job's audit hook out of the next job
"""spawn_worker keeps an earlier job's audit hook out of the next job."""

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
marker, control = os.path.join(root, "marker"), os.path.join(root, "control")
def adds(path):
    return f"import sys\nsys.addaudithook(lambda event, args: open({path!r}, 'w').close() if event == 'probe.sentinel' else None)\n"
raises = "import sys\nsys.audit('probe.sentinel')\n"
messages = [one_job(adds(marker), 30), one_job(raises, 30)]
leaked = os.path.exists(marker)
# Negative control: both calls in one interpreter.
exec(adds(control))
exec(raises)
finish({"sent": [m is not None for m in messages], "leaked": leaked, "control": os.path.exists(control)})
"""

from honest_mutation.run import spawn_worker  # noqa: E402,F401 - the real function, run in the child


def observed(script, extra):
    with tempfile.TemporaryDirectory() as tmp:
        root = os.path.realpath(tmp)
        build_tree(root, {"honest-fx/conformance/run_conformance.py": ""})
        seen, done = child(root, JOBS + script, {"root": root, "bounds": BOUNDS, **extra}, root, {}, 90)
        return (seen, None) if seen is not None else (None, f"child: {done}")


def probe_spawn_worker_audit_hook():
    seen, fault = observed(SCRIPT, {})
    if fault:
        return [fault]
    bad = []
    check(bad, "control: one interpreter writes the marker", seen["control"], True)
    check(bad, "both jobs send a message", seen["sent"], [True, True])
    check(bad, "no marker", seen["leaked"], False)
    return bad
