# scenario: schedule_report keeps the record diagnostic when the report cannot be written
# inherits: hd=python/honest-mutation/honest-mutation.hd::schedule_report -> feature=specs/features/honest-mutation.feature::schedule_report keeps the record diagnostic when the report cannot be written
"""schedule_report keeps the record diagnostic when the report cannot be written."""

import importlib.util
import json
import os
import pathlib
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent.parent
HOSTS = ()  # no flat module is copied into the synthetic tree
BOUNDS = {"timeout_seconds": 30, "deadline_seconds": 45, "memory_bytes": 536870912}


def check(bad, label, got, expect):
    if got != expect:
        bad.append(f"{label}: got {got!r}, expected {expect!r}")


def build_tree(root, files):
    for name in HOSTS:
        spec = importlib.util.find_spec(name)
        pathlib.Path(root, f"{name}.py").write_text(spec.loader.get_source(name), encoding="utf-8")
    base = {"pyproject.toml": "[tool.uv.workspace]\n", "uv.lock": "version = 1\n"}
    for path, text in {**base, **files}.items():
        target = pathlib.Path(root, path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")


def child(root, script, payload, cwd, environment, timeout):
    result = pathlib.Path(root, "result.json")
    result.unlink(missing_ok=True)
    paths = [root, *[p for p in sys.path if p and pathlib.Path(p).resolve() != HERE]]
    env = {**os.environ, "PYTHONPATH": os.pathsep.join(paths), "PYTHONDONTWRITEBYTECODE": "1", **environment}
    env = {key: value for key, value in env.items() if value is not None}
    try:
        done = subprocess.run([sys.executable, "-c", script, json.dumps(payload), str(result)], cwd=cwd, env=env,
                              text=True, capture_output=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return None, "timed out"
    if not result.exists():
        return None, f"exit {done.returncode}: {done.stderr[-400:]}"
    return json.loads(result.read_text()), done

SPY = r"""
import json, os, sys
payload, result_path = json.loads(sys.argv[1]), sys.argv[2]
root = payload["root"]
import honest_mutation.run as mutate_report_run
from _support import mutation_sources
OWN = mutation_sources(mutate_report_run)
calls = []

def plain(value):
    return json.loads(json.dumps(value, default=repr))

def profile(frame, event, arg):
    code = frame.f_code
    if code.co_filename in OWN and event in ("call", "return"):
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
    status = getattr(mutate_report_run, payload["function"])(payload["argv"], root, payload["bounds"], payload["workers"], *([__import__("os").environ.get("PATH"), None, __import__("os").path.realpath(root)] if payload["function"] == "schedule_report" else []))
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


from honest_mutation.run import schedule_report  # noqa: E402,F401 - the real function, run in the child

CLOSING_PASSED = "mutate: every mutant is caught or declared equivalent \u2014 the suite is mutation-adequate."


def scheduled(bad, label, files, argv, workers, bounds):
    with tempfile.TemporaryDirectory() as tmp:
        root = os.path.realpath(tmp)
        build_tree(root, files)
        seen, done = observe(root, "schedule_report", argv, workers, bounds)
        if seen is None:
            bad.append(f"{label}: {done}")
            return None, None, root
        check(bad, f"{label} raised", seen["raised"], None)
        return seen, done, root


RECORD = "honest-{}/conformance/mutants_setaside.json"
MODES = (False, True)


def judged(bad, label, files, modules, report, record_modes, out_path):
    """One run. record_modes names the set-aside files to make unreadable."""
    with tempfile.TemporaryDirectory() as tmp:
        root = os.path.realpath(tmp)
        build_tree(root, files)
        locked = [pathlib.Path(root, RECORD.format(name)) for name in record_modes]
        for path in locked:
            path.chmod(0)
        argv = ([f"--evidence-report={root}/{out_path}"] if report else []) + modules
        try:
            seen, done = observe(root, "schedule_report", argv, 2, BOUNDS)
        finally:
            for directory, _, _ in os.walk(root):
                os.chmod(directory, 0o755)
            for path in locked:
                path.chmod(0o644)
        if seen is None:
            bad.append(f"{label}: {done}")
            return None
        check(bad, f"{label} raised", seen["raised"], None)
        return seen


def before_spawn(seen, name):
    """The record diagnostics and spawns of one module, in the order they happened."""
    wanted = ("print_record_fault", "spawn_worker")
    return [c["name"] for c in seen["calls"] if c["event"] == "call" and c["name"] in wanted and c["args"]["module"] == name]


def told(seen):
    return [a["module"] for a in called(seen, "print_record_fault")]


def gates(seen):
    return [t["gate_status"] for t in answered(seen, "tally_gate")]


def closing(seen):
    return [a["gate_status"] for a in called(seen, "print_closing")]


def probe_schedule_report_record_unwritable():
    bad = []
    files = {**module("fx", "caught"), RECORD.format("fx"): "{"}
    for label, out_path, extra in (("unwritable path", "absent-dir/out.json", []), ("session fault", "out.json", ["uv.lock"])):
        with tempfile.TemporaryDirectory() as tmp:
            root = os.path.realpath(tmp)
            build_tree(root, files)
            for name in extra:
                pathlib.Path(root, name).chmod(0)
            try:
                seen, done = observe(root, "schedule_report", [f"--evidence-report={root}/{out_path}", "fx"], 2, BOUNDS)
            finally:
                for name in extra:
                    pathlib.Path(root, name).chmod(0o644)
        if seen is None:
            bad.append(f"{label}: {done}")
            continue
        check(bad, f"{label} raised", seen["raised"], None)
        check(bad, f"{label} told", told(seen), ["fx"])
        check(bad, f"{label} print_refusal", len(called(seen, "print_refusal")), 0)
        check(bad, f"{label} closing", closing(seen), [1])
        check(bad, f"{label} status", seen["status"], 3)
    return bad
