# scenario: run_report returns the status the session ending gives
# inherits: hd=python/honest-mutation/honest-mutation.hd::run_report -> feature=specs/features/honest-mutation.feature::run_report returns the status the session ending gives
"""run_report returns the status the session ending gives."""

from _workspace import build_tree as copy_source_tree, child
import json
import os
import pathlib
import subprocess
import sys
import tempfile


def check(bad, label, got, expect):
    if got != expect:
        bad.append(f"{label}: got {got!r}, expected {expect!r}")

HERE = pathlib.Path(__file__).resolve().parent.parent
CLOSING_PASSED = "mutate: every mutant is caught or declared equivalent \u2014 the suite is mutation-adequate."
CLOSING_FAILED = ("mutate: add a conformance case that catches each survivor above, or declare it equivalent "
                  "with a reason in conformance/mutants_setaside.json. An UNDECIDED mutant is not a survivor "
                  "and not a catch: its run never finished, so nothing judged it. Give it room to finish, or "
                  "declare it non-terminating with that reason once someone has looked.")
BOUNDS = {"timeout_seconds": 30, "deadline_seconds": 45, "memory_bytes": 536870912}
SUITE = """import pathlib
import sys
HERE = pathlib.Path(__file__).resolve().parent
with open(HERE.parent.parent / "runs.log", "a") as log:
    log.write("run\\n")
sys.path.insert(0, str(HERE.parent / "src"))
from honest_fx import f
sys.exit(0 if @HOLDS@ else 1)
"""
# "caught": the suite pins the value, so every change fails it. "survivor": it only calls f.
HOLDS = {"caught": "f() == 1", "survivor": "[f()]"}

# The loaded source of the unit under test is handed to the tree, so a mutated or reference
# source in this process is the one the child runs.
def build_tree(root, suite):
    files = {
        "honest-fx/src/honest_fx/__init__.py": "def f():\n    return 1\n",
        "honest-fx/conformance/run_conformance.py": SUITE.replace("@HOLDS@", HOLDS[suite]),
        "honest-fx/pyproject.toml": "[project]\nname = 'honest-fx'\n",
        "pyproject.toml": "[tool.uv.workspace]\n",
        "uv.lock": "version = 1\n",
    }
    copy_source_tree(root, files)


CHILD = r"""
import json, os, sys
payload, result_path = json.loads(sys.argv[1]), sys.argv[2]
root, function, argv, workers, bounds = (payload[key] for key in ("root", "function", "argv", "workers", "bounds"))
import honest_mutation.run as mutate_report_run
unit = getattr(mutate_report_run, function)
OWN = {os.path.join(root, ".harness", "src", "honest_mutation", name) for name in ("report.py", "run.py", "fixture_lifecycle.py", "schedule_results.py", "worker.py")}
calls, returns, reads, live = [], {}, [], []

def profile(frame, event, arg):
    code = frame.f_code
    if code.co_filename in OWN and event in ("call", "return"):
        if event == "call":
            seen = {"name": code.co_name}
            for key in ("workers", "gate_status"):
                if key in frame.f_locals:
                    seen[key] = frame.f_locals[key]
            if code.co_name == "print_refusal":
                seen["fault"] = frame.f_locals["fault"]
            calls.append(seen)
        elif code.co_name in ("end_session", "open_session"):
            returns[code.co_name] = arg

def hook(event, args):
    if live and event == "open" and isinstance(args[0], (str, bytes)):
        path = os.path.realpath(os.fsdecode(args[0]))
        if path.startswith((os.path.join(root, "honest-"), os.path.join(root, "uv.lock"))):
            reads.append(os.path.relpath(path, root))

sys.addaudithook(hook)
live.append(True)
sys.setprofile(profile)
status, raised = None, None
try:
    status = unit(argv, root, bounds, workers, *([__import__("os").environ.get("PATH")] if function == "schedule_report" else []))
except BaseException as error:
    raised = type(error).__name__
finally:
    sys.setprofile(None)
    live.clear()
with open(result_path, "w") as handle:
    json.dump({"status": status, "raised": raised, "calls": calls, "returns": returns, "reads": reads}, handle, default=repr)
"""


def run(root, function, argv, workers):
    payload = {"root": root, "function": function, "argv": argv, "workers": workers, "bounds": BOUNDS}
    return child(root, CHILD, payload, root, {}, 120)


def named(seen, name):
    return [call for call in seen["calls"] if call["name"] == name]


def suite_ran(root):
    return pathlib.Path(root, "runs.log").exists()


from honest_mutation.run import run_report  # noqa: E402,F401 - the real function, run in the child

_CASES = [
    {"suite": "caught", "workers": 1, "status": 0},
    {"suite": "survivor", "workers": 3, "status": 1},
]


def probe_run_report_status():
    bad = []
    for case in _CASES:
        with tempfile.TemporaryDirectory() as tmp:
            root = os.path.realpath(tmp)
            build_tree(root, case["suite"])
            label = case["suite"]
            seen, done = run(root, "run_report", [f"--evidence-report={root}/out.json", "fx"], case["workers"])
            if seen is None:
                bad.append(f"{label}: no result: {done}")
                continue
            check(bad, f"{label} raised", seen["raised"], None)
            check(bad, f"{label} schedule_report calls", len(named(seen, "schedule_report")), 1)
            check(bad, f"{label} status", seen["status"], case["status"])
            check(bad, f"{label} status is the session ending's", seen["status"], seen["returns"].get("end_session"))
            schedules = [call["workers"] for call in named(seen, "start_schedule")]
            check(bad, f"{label} worker counts handed on", sorted(set(schedules)), [case["workers"]])
    return bad
