# scenario: spawn_worker answers NOTHING when its process does not start
# inherits: hd=python/honest-mutation/honest-mutation.hd::spawn_worker -> feature=specs/features/honest-mutation.feature::spawn_worker answers NOTHING when its process does not start
"""spawn_worker answers NOTHING when its process does not start.

Each arm runs the real spawn_worker in its own child. Every child first makes one worker with no fault (the control).

REAL FAULTS: "first pipe" and "second pipe" lower RLIMIT_NOFILE; "start" and "BaseException" hand over a fixture that
the spawn start method cannot pickle. LABELLED STAND-INS: "build" replaces the spawn context's Process; "close raises"
makes the first Connection.close raise OSError after it has closed.

NOT PROBED: the parent's close of the child's ends raising after the start, and the kill and join of that process.
"""

import json
import os
import pathlib
import subprocess
import sys
import tempfile

from _support import SRC
from honest_mutation.run import read_replication_laws
from honest_mutation.run import spawn_worker  # noqa: E402,F401 - the real function, run in the child

CHILD = r'''
import gc, json, multiprocessing, os, pathlib, resource, sys, threading
import multiprocessing.connection as connection
import honest_mutation.run as unit

arm, root = sys.argv[1], sys.argv[2]
BOUNDS = {"timeout_seconds": 5, "deadline_seconds": 10, "memory_bytes": 536870912}
directory = os.path.join(root, "fixture")
os.mkdir(directory)
fixture = {"target": "unused", "directory": directory}
made, closed, pipes, starts = [], [], [], []

def profile(frame, event, arg):
    if event == "c_call" and arg is os.pipe and frame.f_code.co_filename == connection.__file__:
        pipes.append(1)
    if event != "call":
        return
    code = frame.f_code
    if code.co_filename == connection.__file__ and code.co_name == "__init__" and "handle" in code.co_varnames:
        made.append(frame.f_locals["self"])  # held, so that garbage collection cannot close an end for the unit
    if code.co_filename == connection.__file__ and code.co_name == "close" and "self" in frame.f_locals:
        closed.append(frame.f_locals["self"])
    if code.co_name == "start" and code.co_filename.endswith(os.path.join("multiprocessing", "process.py")):
        starts.append(1)

def open_fds():
    found = []
    for number in range(512):
        try:
            os.fstat(number)
        except OSError:
            continue
        found.append(number)
    return found

sys.setprofile(profile)
handle = unit.spawn_worker(root, "fx", 0, BOUNDS, fixture, {})
sys.setprofile(None)
control = {"keys": sorted(handle), "alive": handle["process"].is_alive(), "ends": len(made), "pipes": len(pipes),
           "starts": len(starts), "reaped": unit.reap_worker(handle)}
del handle
for items in (made, closed, pipes, starts):
    items.clear()
gc.collect()
out = {"control": control}

if arm != "control":
    class Unpicklable:
        def __reduce__(self):
            raise KeyboardInterrupt("raised while the process starts")

    given = dict(fixture)
    if arm in ("start", "close raises"):
        given["lock"] = threading.Lock()
    if arm == "BaseException":
        given["stop"] = Unpicklable()
    if arm == "build":
        def refuse(*args, **kwargs):
            out["stand_in_used"] = True
            raise RuntimeError("stand-in: the process cannot be built")
        multiprocessing.get_context("spawn").Process = refuse
    if arm == "close raises":
        real_close, failed = connection.Connection.close, []
        def close(self):
            closed.append(self)
            real_close(self)
            if not failed:
                failed.append(1)
                out["stand_in_used"] = True
                raise OSError("stand-in: close refused")
        connection.Connection.close = close
    before = open_fds()
    limit = resource.getrlimit(resource.RLIMIT_NOFILE)
    if arm in ("first pipe", "second pipe"):
        free = [n for n in range(512) if n not in before]
        resource.setrlimit(resource.RLIMIT_NOFILE, (free[0] if arm == "first pipe" else free[1] + 1, limit[1]))
    sys.setprofile(profile)
    try:
        value = unit.spawn_worker(root, "fx", 0, BOUNDS, given, {})
        out["answer"] = "NOTHING" if value is None else "a value"
    except BaseException as error:
        out["answer"] = "raised " + type(error).__name__
    finally:
        sys.setprofile(None)
        resource.setrlimit(resource.RLIMIT_NOFILE, limit)
    out.update(pipes=len(pipes), starts=len(starts), ends=len(made),
               unclosed=len([end for end in made if all(end is not other for other in closed)]),
               leaked=len(set(open_fds()) - set(before)),
               children=len(multiprocessing.active_children()), fixture_kept=os.path.isdir(directory))
print(json.dumps(out))
'''

# arm: (answer, pipe attempts, start attempts, pipe ends made)
ARMS = {
    "control": None,
    "first pipe": ("NOTHING", 1, 0, 0),
    "second pipe": ("NOTHING", 2, 0, 2),
    "build": ("NOTHING", 2, 0, 4),
    "start": ("NOTHING", 2, 1, 4),
    "close raises": ("NOTHING", 2, 1, 4),
    "BaseException": ("raised KeyboardInterrupt", 2, 1, 4),
}


def probe_spawn_worker_start_failed():
    bad = []
    for arm, expected in ARMS.items():
        with tempfile.TemporaryDirectory() as root:
            runner = pathlib.Path(root, "honest-fx", "conformance", "run_conformance.py")
            runner.parent.mkdir(parents=True)
            runner.write_text("", encoding="utf-8")
            assert read_replication_laws(root, "fx") == [], "fx is on the replication path"
            env = {**os.environ, "PYTHONPATH": os.pathsep.join([str(SRC), *filter(None, sys.path)]), "PYTHONDONTWRITEBYTECODE": "1"}
            done = subprocess.run([sys.executable, "-c", CHILD, arm, root], env=env, cwd=root, capture_output=True, text=True, timeout=60)
        if done.returncode:
            bad.append(f"{arm}: child ended {done.returncode}: {done.stderr[-300:]}")
            continue
        got = json.loads(done.stdout.splitlines()[-1])
        want = {"keys": ["process", "results", "tasks", "tree"], "alive": True, "ends": 4, "pipes": 2, "starts": 1, "reaped": True}
        if got["control"] != want:
            bad.append(f"{arm} CONTROL: got {got['control']!r}, expected {want!r}")
        if expected is None:
            continue
        answer, pipes, starts, ends = expected
        want = {"answer": answer, "pipes": pipes, "starts": starts, "ends": ends, "unclosed": 0, "leaked": 0,
                "children": 0, "fixture_kept": True}
        if arm in ("build", "close raises"):
            want["stand_in_used"] = True
        wrong = {key: (got.get(key), value) for key, value in want.items() if got.get(key) != value}
        if wrong:
            bad.append(f"{arm}: (got, expected) {wrong}")
    return bad
