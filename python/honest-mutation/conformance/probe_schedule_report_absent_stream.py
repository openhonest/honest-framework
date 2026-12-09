# scenario: schedule_report keeps the exit status when a stream is absent at start
# inherits: hd=python/honest-mutation/honest-mutation.hd::schedule_report -> feature=specs/features/honest-mutation.feature::schedule_report keeps the exit status when a stream is absent at start
"""schedule_report keeps the exit status when a stream is absent at start."""

import importlib.util
import json
import os
import pathlib
import subprocess
import sys
import tempfile


def check(bad, label, got, expect):
    if got != expect:
        bad.append(f"{label}: got {got!r}, expected {expect!r}")


HOSTS = ()  # no flat module is copied into the synthetic tree
BOUNDS = {"timeout_seconds": 30, "deadline_seconds": 45, "memory_bytes": 536870912}
SUITE = """import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "src"))
from honest_@M@ import f
sys.exit(0 if @HOLDS@ else 1)
"""
HOLDS = {"caught": "f() == 1", "survivor": "[f()]"}
CHILD = r"""
import json, os, sys
root, result_path, argv, workers, bounds = json.loads(sys.argv[1])
import honest_mutation.run as mutate_report_run
from _support import mutation_sources
OWN = mutation_sources(mutate_report_run)
WATCHED = ("print_refusal", "print_record_fault", "print_module", "print_repeat", "print_closing", "end_session", "spawn_worker", "send_job")
calls = []

def profile(frame, event, arg):
    code = frame.f_code
    if code.co_filename in OWN and code.co_name in WATCHED:
        if event == "call":
            seen = {"name": code.co_name}
            for key in ("module", "gate_status"):
                if key in frame.f_locals:
                    seen[key] = frame.f_locals[key]
            calls.append(seen)
        elif event == "return" and code.co_name == "end_session":
            calls.append({"name": "end_session answered", "value": arg})

sys.setprofile(profile)
status, raised = None, None
try:
    status = mutate_report_run.schedule_report(argv, root, bounds, workers, __import__("os").environ.get("PATH"), None, __import__("os").path.realpath(root))
except BaseException as error:
    raised = type(error).__name__ + ": " + str(error)
finally:
    sys.setprofile(None)
with open(result_path, "w") as handle:
    json.dump({"status": status, "raised": raised, "calls": calls}, handle)
sys.exit(1 if raised else status)  # a normal exit, so the interpreter's own exit flush runs
"""


def module(name, suite):
    return {f"honest-{name}/src/honest_{name}/__init__.py": "def f():\n    return 1\n",
            f"honest-{name}/conformance/run_conformance.py": SUITE.replace("@M@", name).replace("@HOLDS@", HOLDS[suite]),
            f"honest-{name}/pyproject.toml": f"[project]\nname = 'honest-{name}'\n"}


def build_tree(root, files):
    for name in HOSTS:
        spec = importlib.util.find_spec(name)
        pathlib.Path(root, f"{name}.py").write_text(spec.loader.get_source(name), encoding="utf-8")
    base = {"pyproject.toml": "[tool.uv.workspace]\n", "uv.lock": "version = 1\n"}
    for path, text in {**base, **files}.items():
        target = pathlib.Path(root, path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")


def launch(root, argv, broken, closed):
    """Run schedule_report with the named descriptors broken (a pipe nobody reads) or closed at start."""
    result = pathlib.Path(root, "result.json")
    result.unlink(missing_ok=True)
    here = pathlib.Path(__file__).resolve().parent.parent
    paths = [root, *[p for p in sys.path if p and pathlib.Path(p).resolve() != here]]
    env = {**os.environ, "PYTHONPATH": os.pathsep.join(paths), "PYTHONDONTWRITEBYTECODE": "1"}
    env.pop("PYTHONUNBUFFERED", None)
    reading, writing = os.pipe()
    os.close(reading)
    streams = {1: subprocess.PIPE, 2: subprocess.PIPE, **{number: writing for number in broken}}

    def close_them():
        for number in closed:
            os.close(number)

    try:
        done = subprocess.run([sys.executable, "-c", CHILD, json.dumps([root, str(result), argv, 2, BOUNDS])],
                              stdout=streams[1], stderr=streams[2], preexec_fn=close_them, text=True, env=env, cwd=root, timeout=150)
    except subprocess.TimeoutExpired:
        return {"exit": "timed out", "raised": None, "calls": [], "out": "", "err": ""}
    finally:
        os.close(writing)
    seen = json.loads(result.read_text()) if result.exists() else {"raised": "no result file", "calls": []}
    return {**seen, "exit": done.returncode, "out": done.stdout or "", "err": done.stderr or ""}


def named(seen, name, key):
    return [c.get(key) for c in seen["calls"] if c["name"] == name]


def count(seen, name):
    return sum(c["name"] == name for c in seen["calls"])


_COUNT = "mutate: honest-fx \u2014 "
_ADVICE = "add a conformance case that catches each survivor above"


def probe_schedule_report_absent_stream():
    bad = []
    with tempfile.TemporaryDirectory() as tmp:
        root = os.path.realpath(tmp)
        build_tree(root, module("fx", "survivor"))
        # The control with both streams open shows which message belongs to which stream.
        for closed in ([], [1], [2], [1, 2]):
            label = f"closed {closed}"
            seen = launch(root, ["fx"], [], closed)
            check(bad, f"{label} exit", seen["exit"], 1)
            check(bad, f"{label} raised", seen["raised"], None)
            check(bad, f"{label} stdout messages on stdout", (_COUNT in seen["out"], "SURVIVED" in seen["out"]), (1 not in closed,) * 2)
            check(bad, f"{label} stderr message on stderr", _ADVICE in seen["err"], 2 not in closed)
            check(bad, f"{label} nothing crossed", ("SURVIVED" in seen["err"], _ADVICE in seen["out"]), (False, False))
    return bad
