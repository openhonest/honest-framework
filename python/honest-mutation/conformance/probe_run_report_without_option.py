# scenario: run_report returns the gate status of a run without the report option
# inherits: hd=python/honest-mutation/honest-mutation.hd::run_report -> feature=specs/features/honest-mutation.feature::run_report returns the gate status of a run without the report option
"""run_report returns the gate status of a run without the report option."""

from _workspace import build_tree as copy_source_tree, child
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


SPY = r"""
import json, os, sys
payload, result_path = json.loads(sys.argv[1]), sys.argv[2]
root = payload["root"]
import honest_mutation.run as mutate_report_run
OWN = os.path.join(root, ".harness", "src", "honest_mutation", "run.py")
calls = []

def plain(value):
    return json.loads(json.dumps(value, default=repr))

def profile(frame, event, arg):
    code = frame.f_code
    if code.co_filename == OWN and event in ("call", "return"):
        if event == "call":
            names = code.co_varnames[:code.co_argcount + code.co_kwonlyargcount]
            entry = {"event": "call", "name": code.co_name, "args": plain({n: frame.f_locals[n] for n in names})}
            if code.co_name == "run_report":
                entry["host_workers"] = frame.f_back.f_globals.get("_WORKERS")
            calls.append(entry)
        else:
            calls.append({"event": "return", "name": code.co_name, "value": plain(arg)})

sys.setprofile(profile)
status, raised = None, None
try:
    status = getattr(mutate_report_run, payload["function"])(payload["argv"], root, payload["bounds"], payload["workers"], *([__import__("os").environ.get("PATH")] if payload["function"] == "schedule_report" else []))
except BaseException as error:
    raised = f"{type(error).__name__}: {error}"
finally:
    sys.setprofile(None)
with open(result_path, "w") as handle:
    json.dump({"status": status, "raised": raised, "calls": calls}, handle)
"""

SUITE = """import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "src"))
from honest_@M@ import f
sys.exit(0 if @HOLDS@ else 1)
"""
HOLDS = {"caught": "f() == 1", "survivor": "[f()]", "failed": "f() == 2"}


def module(name, suite):
    return {f"honest-{name}/src/honest_{name}/__init__.py": "def f():\n    return 1\n",
            f"honest-{name}/conformance/run_conformance.py": SUITE.replace("@M@", name).replace("@HOLDS@", HOLDS[suite]),
            f"honest-{name}/pyproject.toml": f"[project]\nname = 'honest-{name}'\n"}


def observe(root, function, argv, workers, bounds):
    payload = {"root": root, "function": function, "argv": argv, "workers": workers, "bounds": bounds}
    return child(root, SPY, payload, root, {}, 150)


def called(seen, name):
    return [c["args"] for c in seen["calls"] if c["event"] == "call" and c["name"] == name]


def answered(seen, name):
    return [c["value"] for c in seen["calls"] if c["event"] == "return" and c["name"] == name]


from honest_mutation.run import run_report  # noqa: E402,F401 - the real function, run in the child


def probe_run_report_without_option():
    bad = []
    for suite, status in (("caught", 0), ("survivor", 1)):
        with tempfile.TemporaryDirectory() as tmp:
            root = os.path.realpath(tmp)
            build_tree(root, module("fx", suite))
            seen, done = observe(root, "run_report", ["fx"], 2, BOUNDS)
            if seen is None:
                bad.append(f"{suite}: {done}")
                continue
            check(bad, f"{suite} raised", seen["raised"], None)
            check(bad, f"{suite} status", seen["status"], status)
    return bad
