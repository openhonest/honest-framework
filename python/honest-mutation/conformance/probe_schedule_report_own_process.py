# scenario: schedule_report runs each job in its own process with no more than workers live
# inherits: hd=python/honest-mutation/honest-mutation.hd::schedule_report -> feature=specs/features/honest-mutation.feature::schedule_report runs each job in its own process with no more than workers live
"""schedule_report runs each job in its own process with no more than workers live."""

import importlib.util
import json
import os
import pathlib
import subprocess
import sys
import tempfile

from honest_test import mutate_source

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


CHILD = r"""
import json, os, sys
payload, result_path = json.loads(sys.argv[1]), sys.argv[2]
import multiprocessing
import honest_mutation.run as unit
status = unit.schedule_report(["fx"], payload["root"], payload["bounds"], payload["workers"], __import__("os").environ.get("PATH"), None, __import__("os").path.realpath(payload["root"]))
alive = []
for line in open(payload["log"]):
    pid = int(line.split()[1])
    try:
        os.kill(pid, 0)
        alive.append(pid)
    except ProcessLookupError:
        pass
with open(result_path, "w") as handle:
    json.dump({"status": status, "caller": os.getpid(), "alive": alive}, handle)
"""

# Every change survives, because the suite only calls f.
SOURCE = "def f(a):\n    return a + 1 + 2 + 3\n"
SUITE = """import os, pathlib, sys, time
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "src"))
from honest_fx import f
def note(what):
    with open(@LOG@, "a") as log:
        log.write(f"{what} {os.getpid()} {time.time()}\\n")
note("start")
time.sleep(0.5)
f(1)
note("end")
"""

from honest_mutation.run import schedule_report  # noqa: E402,F401 - the real function, run in the child


def probe_schedule_report_own_process():
    bad = []
    changes = len(list(mutate_source(SOURCE)))
    for workers in (1, 2, changes + 2):
        with tempfile.TemporaryDirectory() as tmp:
            root = os.path.realpath(tmp)
            log = os.path.join(root, "pids.log")
            build_tree(root, {"honest-fx/src/honest_fx/__init__.py": SOURCE,
                              "honest-fx/conformance/run_conformance.py": SUITE.replace("@LOG@", repr(log)),
                              "honest-fx/pyproject.toml": "[project]\nname = 'honest-fx'\n"})
            seen, done = child(root, CHILD, {"root": root, "bounds": BOUNDS, "workers": workers, "log": log}, root, {}, 150)
            if seen is None:
                bad.append(f"workers={workers} child: {done}")
                continue
            events = sorted((float(t), 1 if what == "start" else -1, int(pid)) for what, pid, t in (line.split() for line in open(log)))
        pids = [pid for _, step, pid in events if step == 1]
        live, most = 0, 0
        for _, step, _ in events:
            live += step
            most = max(most, live)
        check(bad, f"workers={workers} jobs", len(pids), changes + 1)
        check(bad, f"workers={workers} distinct processes", len(set(pids)), changes + 1)
        check(bad, f"workers={workers} none is the caller", seen["caller"] in pids, False)
        check(bad, f"workers={workers} within the limit", most <= workers, True)
        check(bad, f"workers={workers} none left live", seen["alive"], [])
    check(bad, "at least 3 changes", changes >= 3, True)
    return bad
