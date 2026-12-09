# scenario: run_suite answers worker_exception for a BaseException that no ending names
# inherits: hd=python/honest-mutation/honest-mutation.hd::run_suite -> feature=specs/features/honest-mutation.feature::run_suite answers worker_exception for a BaseException that no ending names
"""run_suite answers worker_exception for a BaseException that no ending names."""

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
import signal
import honest_mutation.run as unit
suite = unit.prepare_worker(root, "fx", None, {})
job = {"position": 0, "fqmn": "honest_fx", "path": root + "/honest_fx.py", "source": ""}
if payload.get("unprepared"):
    del job["source"]
handlers = [signal.getsignal(n) for n in (signal.SIGALRM, signal.SIGINT, signal.SIGTERM)]
original = signal.signal
try:
    out = {"run": unit.run_suite(suite, job, 30, False)}
except BaseException as error:
    out = {"raised": type(error).__name__}
signal.signal = original
out["ran"] = os.path.exists(root + "/ran")
out["state"] = hasattr(os, "pzd_left_behind")
out["handlers"] = handlers == [signal.getsignal(n) for n in (signal.SIGALRM, signal.SIGINT, signal.SIGTERM)]
out["finder"] = suite["finder"].specs == {}
with open(result_path, "w") as handle:
    json.dump(out, handle, default=repr)
"""

from honest_mutation.run import run_suite  # noqa: E402,F401 - the real function, run in the child


def observe(bad, files, payload):
    with tempfile.TemporaryDirectory() as tmp:
        root = os.path.realpath(tmp)
        build_tree(root, {path: text.replace('@ROOT@', root) for path, text in files.items()})
        seen, done = child(root, CHILD, {'root': root, **payload}, root, {}, 60)
    if seen is None:
        bad.append(f'child: {done}')
    return seen


def probe_run_suite_base_exception():
    bad = []
    seen = observe(bad, {'honest-fx/conformance/run_conformance.py': 'import pathlib\npathlib.Path("@ROOT@/ran").touch()\nimport os, signal\nos.pzd_left_behind = 1\nsignal.signal(signal.SIGINT, signal.SIG_IGN)\nraise KeyboardInterrupt\n'}, {})
    if seen:
        check(bad, "answer", (seen.get("run"), seen.get("raised")), ({'ending': 'worker_exception', 'errno': None}, None))
        check(bad, "ran, state left, handlers restored, finder cleared", (seen["ran"], seen["state"], seen["handlers"], seen["finder"]), (True, False, True, True))
    return bad
