# scenario: schedule_report refuses an invalid request before any suite
# inherits: hd=python/honest-mutation/honest-mutation.hd::schedule_report -> feature=specs/features/honest-mutation.feature::schedule_report refuses an invalid request before any suite
"""schedule_report refuses an invalid request before any suite."""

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
HOSTS = ()  # no flat module is copied into the synthetic tree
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
    import importlib.util
    for name in HOSTS:
        spec = importlib.util.find_spec(name)
        pathlib.Path(root, f"{name}.py").write_text(spec.loader.get_source(name), encoding="utf-8")
    files = {
        "honest-fx/src/honest_fx/__init__.py": "def f():\n    return 1\n",
        "honest-fx/conformance/run_conformance.py": SUITE.replace("@HOLDS@", HOLDS[suite]),
        "honest-fx/pyproject.toml": "[project]\nname = 'honest-fx'\n",
        "pyproject.toml": "[tool.uv.workspace]\n",
        "uv.lock": "version = 1\n",
    }
    for path, text in files.items():
        target = pathlib.Path(root, path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")


CHILD = r"""
import json, os, sys
root, result_path, function, argv, workers, bounds = json.loads(sys.argv[1])
import honest_mutation.run as mutate_report_run
unit = getattr(mutate_report_run, function)
OWN = {os.path.join(os.path.dirname(mutate_report_run.__file__), name) for name in ("run.py", "report.py", "fixture_lifecycle.py", "schedule_results.py", "worker.py")}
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
    status = unit(argv, root, bounds, workers, *([__import__("os").environ.get("PATH"), None, __import__("os").path.realpath(root)] if function == "schedule_report" else []))
except BaseException as error:
    raised = type(error).__name__
finally:
    sys.setprofile(None)
    live.clear()
with open(result_path, "w") as handle:
    json.dump({"status": status, "raised": raised, "calls": calls, "returns": returns, "reads": reads}, handle, default=repr)
"""


def run(root, function, argv, workers, closed_stderr=False):
    result = pathlib.Path(root, "result.json")
    env = {**os.environ, "PYTHONPATH": os.pathsep.join([root, *[p for p in sys.path if p and pathlib.Path(p).resolve() != HERE]]), "PYTHONDONTWRITEBYTECODE": "1"}
    payload = json.dumps([root, str(result), function, argv, workers, BOUNDS])
    reading, writing = os.pipe()
    os.close(reading)
    try:
        done = subprocess.run([sys.executable, "-c", CHILD, payload], cwd=root, env=env, text=True, timeout=120,
                              stdout=subprocess.PIPE, stderr=writing if closed_stderr else subprocess.PIPE)
    finally:
        os.close(writing)
    if not result.exists():
        return None, done
    return json.loads(result.read_text()), done


def named(seen, name):
    return [call for call in seen["calls"] if call["name"] == name]


def suite_ran(root):
    return pathlib.Path(root, "runs.log").exists()


from honest_mutation.run import schedule_report  # noqa: E402,F401 - the real function, run in the child

_CASES = [
    {"name": "wrong syntax", "argv": ["--evidence-report", "fx"], "problem": "bad_option"},
    {"name": "no selector", "argv": ["--evidence-report=out.json"], "problem": "selector_count"},
    {"name": "two selectors", "argv": ["--evidence-report=out.json", "fx", "check"], "problem": "selector_count"},
]
FORBIDDEN = ("read_sources", "read_set_aside", "read_run_files", "read_changes", "spawn_worker", "send_job",
             "print_record_fault", "print_module", "print_repeat", "print_closing", "end_session", "finish_report", "write_report")


def probe_schedule_report_refusal():
    bad = []
    for case in _CASES:
        for closed in (False, True):
            with tempfile.TemporaryDirectory() as tmp:
                root = os.path.realpath(tmp)
                build_tree(root, "caught")
                label = f"{case['name']}{' closed stderr' if closed else ''}"
                seen, done = run(root, "schedule_report", case["argv"], 2, closed_stderr=closed)
                if seen is None:
                    bad.append(f"{label}: no result, exit {done.returncode}")
                    continue
                check(bad, f"{label} raised", seen["raised"], None)
                check(bad, f"{label} status", seen["status"], 3)
                refusals = named(seen, "print_refusal")
                check(bad, f"{label} print_refusal calls", len(refusals), 1)
                fault = ((seen["returns"].get("open_session") or {}).get("request") or {}).get("fault") or {}
                check(bad, f"{label} refused fault problem", fault.get("problem"), case["problem"])
                check(bad, f"{label} refused fault", [call["fault"] for call in refusals], [fault])
                check(bad, f"{label} stdout", done.stdout, "")
                if not closed:
                    check(bad, f"{label} stderr", done.stderr, f"mutate: report not written: {case['problem']}: {fault.get('remedy')}\n")
                check(bad, f"{label} forbidden calls", [c["name"] for c in seen["calls"] if c["name"] in FORBIDDEN], [])
                check(bad, f"{label} inputs read", seen["reads"], [])
                check(bad, f"{label} suite ran", suite_ran(root), False)
                check(bad, f"{label} report written", pathlib.Path(root, "out.json").exists(), False)
    return bad
