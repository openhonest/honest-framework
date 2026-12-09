# scenario: schedule_report catches signals once before the first cluster or process and releases them last
# inherits: hd=python/honest-mutation/honest-mutation.hd::schedule_report -> feature=specs/features/honest-mutation.feature::schedule_report catches signals once before the first cluster or process and releases them last
"""schedule_report catches signals once before the first cluster or process and releases them last."""

# Shared text of every probe. STAND-IN PROGRAMS: initdb, pg_ctl and psql here are recording scripts.
# They verify what the unit invokes and in what order. No PostgreSQL server is started and nothing a live server enforces is checked.

from _replication import LAW_FILES
import importlib.util
import json
import os
import pathlib
import re
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
import time

from honest_mutation.run import schedule_report  # noqa: E402,F401 - the real function, run in the child

HERE = pathlib.Path(__file__).resolve().parent.parent
HOSTS = ()  # no flat module is copied into the synthetic tree
BOUNDS = {"timeout_seconds": 30, "deadline_seconds": 45, "memory_bytes": 536870912}
BASE = pathlib.Path(f"/tmp/honest-mutation-{os.geteuid()}")
ALL = ("initdb", "pg_ctl", "psql")

STAND_IN = r'''#!@PYTHON@
# STAND-IN, not PostgreSQL.
import json, os, pathlib, signal, stat, subprocess, sys, time
here = pathlib.Path(__file__).resolve().parent
name, argv = pathlib.Path(__file__).name, sys.argv[1:]
plan = json.loads((here.parent / "plan.json").read_text())
text = " ".join(argv)
for flag, value in zip(argv, argv[1:]):
    if flag in ("-f", "--file") and value != "-":
        text += " " + pathlib.Path(value).read_text()
if name == "psql" and not sys.stdin.isatty():
    text += " " + sys.stdin.read()
text = " ".join(text.split()).replace('"', "")

def value_of(*flags):
    for i, arg in enumerate(argv):
        for flag in flags:
            if arg == flag and i + 1 < len(argv):
                return argv[i + 1]
            if arg.startswith(flag + "=") or (len(flag) == 2 and arg.startswith(flag) and len(arg) > 2):
                return arg[len(flag):].lstrip("=")

def mode(path):
    try:
        return stat.S_IMODE(os.lstat(path).st_mode)
    except OSError:
        return None

data = value_of("-D", "--pgdata")
entry = {"event": "command", "name": name, "dir": here.name, "argv": argv, "text": text, "pid": os.getpid(),
         "own_session": os.getsid(0) == os.getpid(), "env": dict(os.environ)}
pwfile = value_of("--pwfile")
if pwfile:
    entry["pwfile"] = {"path": pwfile, "mode": mode(pwfile), "text": pathlib.Path(pwfile).read_text()}
if name == "pg_ctl" and "start" in argv and data:
    directory = pathlib.Path(data).parent
    entry["modes"] = {"base": mode(directory.parent), "directory": mode(directory), "s": mode(directory / "s"),
                      "owner": mode(str(directory) + ".owner")}
    entry["conf"] = " ".join(p.read_text() for p in pathlib.Path(data).glob("*.conf"))

def log(item):
    with open(plan["events"], "a") as handle:
        handle.write(json.dumps(item) + "\n")

log(entry)
for rule in plan["rules"]:
    if rule["name"] != name or rule["contains"].lower() not in text.lower():
        continue
    counter = here.parent / f"count-{rule['id']}"
    seen = int(counter.read_text()) + 1 if counter.exists() else 1
    counter.write_text(str(seen))
    if seen <= rule.get("skip", 0) or seen > rule.get("skip", 0) + rule.get("times", 99):
        continue
    if rule["do"] == "fail":
        sys.exit(1)
    if rule["do"] == "signal":
        os.kill(int((here.parent / "parent").read_text()), rule["signal"])
        log({"event": "signalled", "name": name, "pid": os.getpid()})
    if rule["do"] == "hang":
        child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(120)"])
        log({"event": "hung", "pid": os.getpid(), "child": child.pid, "group": os.getpgid(0), "child_group": os.getpgid(child.pid)})
        time.sleep(120)
if name == "initdb" and data:
    pathlib.Path(data).mkdir(exist_ok=True)
    os.chmod(data, 0o700)
    (pathlib.Path(data) / "postgresql.conf").touch()
if name == "pg_ctl" and data:
    pid = pathlib.Path(data, "postmaster.pid")
    if "start" in argv:
        pid.write_text("stand-in\n")
    if "stop" in argv:
        pid.unlink(missing_ok=True)
log({"event": "done", "name": name, "pid": os.getpid()})
'''

CHILD = r'''
import json, os, pathlib, signal, sys
payload = json.loads(sys.argv[1])
tmp, events = payload["tmp"], payload["events"]
pathlib.Path(tmp, "parent").write_text(str(os.getpid()))

def log(item):
    with open(events, "a") as handle:
        handle.write(json.dumps(item, default=repr) + "\n")

def audit(event, args):
    if event == "subprocess.Popen":
        program, argv, _, env = args
        program = os.fsdecode(program)
        if os.path.basename(program) in ("initdb", "pg_ctl", "psql", "postgres"):
            found = program if os.sep in program else __import__("shutil").which(program, path=(env or os.environ).get("PATH"))
            if not found or not os.path.realpath(found).startswith(os.path.realpath(tmp) + os.sep):
                log({"event": "escaped", "program": str(found or program)})
                raise RuntimeError("probe guard: refused a program outside the stand-in directories")
    if event == "os.rename":
        log({"event": "rename", "from": os.fsdecode(args[0]), "to": os.fsdecode(args[1])})
    if event == "os.mkdir":
        log({"event": "mkdir", "path": os.fsdecode(args[0])})
    if event == "open" and isinstance(args[0], str) and args[0].endswith(".owner") and args[2] & (os.O_WRONLY | os.O_RDWR):
        log({"event": "write_open", "path": args[0]})

import honest_mutation.run as unit
# Discovery is cut to this case's own directory. The fixed system directories are covered, as text and on made places, by the search_places and read_binaries probes.
_case, _places = os.path.dirname(os.getcwd()) + os.sep, unit.search_places
unit.search_places = lambda listed: [place for place in _places(listed) if place.startswith(_case)]
from _support import mutation_sources
OWN = mutation_sources(unit)
counts = {}

def plain(value):
    return json.loads(json.dumps(value, default=repr))

def profile(frame, event, arg):
    code = frame.f_code
    if code.co_filename not in OWN or event not in ("call", "return"):
        return
    name = code.co_name
    if event == "call":
        names = code.co_varnames[:code.co_argcount]
        log({"event": "call", "name": name, "args": plain({n: frame.f_locals[n] for n in names})})
    else:
        log({"event": "return", "name": name, "value": plain(arg)})
    counts[event, name] = counts.get((event, name), 0) + 1
    for hook in payload["hooks"]:
        if (hook["on"], hook["name"], hook["nth"]) == (event, name, counts[event, name]):
            log({"event": "signalled", "name": name, "signal": hook["signal"]})
            os.kill(os.getpid(), hook["signal"])

def inject(name, spec):
    real = getattr(unit, name)
    seen = []
    def stand_in(*args):
        seen.append(1)
        if spec["do"] == "raise" and len(seen) == spec["nth"]:
            log({"event": "injected", "name": name})
            raise {"RuntimeError": RuntimeError, "KeyboardInterrupt": KeyboardInterrupt}[spec["error"]]("injected")
        value = real(*args)
        if spec["do"] == "false" and len(seen) == spec["nth"]:
            log({"event": "injected", "name": name})
            return False
        return value
    setattr(unit, name, stand_in)

for name, spec in payload["inject"].items():
    if hasattr(unit, name):
        inject(name, spec)
if payload["umask"] is not None:
    os.umask(payload["umask"])
if payload["returning"]:
    for number in (signal.SIGINT, signal.SIGTERM):
        signal.signal(number, lambda got, frame: log({"event": "handled", "number": int(got)}))
before = dict(os.environ)
sys.addaudithook(audit)
sys.setprofile(profile)
value, raised = None, None
try:
    value = getattr(unit, payload["function"])(*payload["args"])
except BaseException as error:
    raised = type(error).__name__
    log({"event": "raised", "error": f"{raised}: {error}"})
finally:
    sys.setprofile(None)
log({"event": "end", "value": plain(value), "raised": raised, "environ_unchanged": dict(os.environ) == before})
'''


def check(bad, label, got, expect):
    if got != expect:
        bad.append(f"{label}: got {got!r}, expected {expect!r}")


def stand_ins(directory, names):
    directory.mkdir()
    for name in names:
        target = directory / name
        target.write_text(STAND_IN.replace("@PYTHON@", sys.executable))
        target.chmod(0o700)


SOURCE = "def f():\n    return 1\n\n\ndef g():\n    return 2\n"
SUITE = """import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "src"))
from honest_@M@ import f, g
sys.exit(0 if (f(), g()) == (1, 2) else 1)
"""


def build_tree(root):
    for name in HOSTS:
        spec = importlib.util.find_spec(name)
        pathlib.Path(root, f"{name}.py").write_text(spec.loader.get_source(name), encoding="utf-8")
    files = {"pyproject.toml": "[tool.uv.workspace]\n", "uv.lock": "version = 1\n"}
    for name in ("persist", "fx"):
        files[f"honest-{name}/src/honest_{name}/__init__.py"] = SOURCE
        files[f"honest-{name}/conformance/run_conformance.py"] = SUITE.replace("@M@", name)
        files[f"honest-{name}/pyproject.toml"] = f"[project]\nname = 'honest-{name}'\n"
    files |= LAW_FILES
    for path, text in files.items():
        target = pathlib.Path(root, path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")


def prepare(tmp, path=(("bin", ALL),), rules=()):
    os.environ["PROBE_BASE"] = f"{os.path.realpath(tmp)}/honest-mutation"
    for directory, names in path:
        stand_ins(pathlib.Path(tmp, directory), names)
    pathlib.Path(tmp, "events.jsonl").touch(mode=0o600)  # made before any child sets a restrictive umask
    rules = [{**rule, "id": number} for number, rule in enumerate(rules)]
    pathlib.Path(tmp, "plan.json").write_text(json.dumps({"events": f"{tmp}/events.jsonl", "rules": rules}))
    return [f"{tmp}/{directory}" for directory, _ in path]


def events(tmp):
    log = pathlib.Path(tmp, "events.jsonl")
    return [json.loads(line) for line in log.read_text().splitlines()] if log.exists() else []


def start(tmp, function, args, path, hooks=(), inject=None, umask=None, environment=None, returning=False, files=None):
    root = f"{tmp}/root"
    os.mkdir(root)
    build_tree(root)
    for name, text in (files or {}).items():
        pathlib.Path(root, name).write_text(text)
    args = [a.replace("@ROOT@", root) if isinstance(a, str) else [x.replace("@ROOT@", root) for x in a] if isinstance(a, list) else a for a in args]
    paths = [root, *[p for p in sys.path if p and pathlib.Path(p).resolve() != HERE]]
    env = {**os.environ, "PYTHONPATH": os.pathsep.join(paths), "PYTHONDONTWRITEBYTECODE": "1",
           "PATH": os.pathsep.join([*path, "/bin"]), **(environment or {})}
    payload = {"tmp": tmp, "events": f"{tmp}/events.jsonl", "function": function, "args": args + [env["PATH"], None, os.path.realpath(os.path.dirname(os.environ["PROBE_BASE"]))] if function == "schedule_report" else args,
               "hooks": list(hooks), "inject": inject or {}, "umask": umask, "returning": returning}
    return subprocess.Popen([sys.executable, "-c", CHILD, json.dumps(payload)], cwd=root, env=env, start_new_session=True,
                            stdin=subprocess.DEVNULL, stdout=open(f"{tmp}/out", "w"), stderr=open(f"{tmp}/err", "w"))


def finish(bad, label, tmp, process):
    try:
        process.wait(timeout=90)
    except subprocess.TimeoutExpired:
        os.killpg(process.pid, signal.SIGKILL)
        process.wait()
        bad.append(f"{label}: timed out")
    seen = {"events": events(tmp), "code": process.returncode, "pid": process.pid, "err": pathlib.Path(tmp, "err").read_text()[-300:]}
    for item in seen["events"]:
        if item["event"] == "escaped":
            bad.append(f"{label}: tried to run a real program {item['program']}")
    return seen


def own_entries(pid):
    base = pathlib.Path(f"{os.environ['PROBE_BASE']}-{os.geteuid()}")
    return sorted(base.glob(f"{pid}-*")) if base.is_dir() else []


def discard(pid):
    # Only what the probe's own child made: entries named by its process ID under the fixed base.
    for entry in own_entries(pid):
        if entry.is_dir() and not entry.is_symlink():
            shutil.rmtree(entry, ignore_errors=True)
        else:
            entry.unlink(missing_ok=True)


def calls(seen, name):
    return [e["args"] for e in seen["events"] if e["event"] == "call" and e["name"] == name]


def answers(seen, name):
    return [e["value"] for e in seen["events"] if e["event"] == "return" and e["name"] == name]


def where(seen, name, event="call"):
    return [i for i, e in enumerate(seen["events"]) if e["event"] == event and e.get("name") == name]


def commands(seen, name=None):
    return [e for e in seen["events"] if e["event"] == "command" and name in (None, e["name"])]


def ending(seen):
    return next((e for e in seen["events"] if e["event"] == "end"), {"value": None, "raised": "no end", "environ_unchanged": None})


def alive(pid):
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    return "Z" not in subprocess.run(["/bin/ps", "-o", "stat=", "-p", str(pid)], capture_output=True, text=True).stdout


def gone(pids):
    for _ in range(100):
        left = [p for p in pids if alive(p)]
        if not left:
            return []
        time.sleep(0.1)
    return left


def job_pids(seen):
    return [int(m.group(1)) for value in answers(seen, "spawn_worker") for m in [re.search(r"pid=(\d+)", json.dumps(value))] if m]


def run(bad, label, argv, rules=(), hooks=(), inject=None, raised=None, signalled=None, remains=False, returning=False, files=None, workers=2):
    with tempfile.TemporaryDirectory() as tmp:
        process = start(tmp, "schedule_report", [argv, "@ROOT@", BOUNDS, workers], prepare(tmp, rules=rules), hooks=hooks, inject=inject, returning=returning, files=files)
        try:
            seen = finish(bad, label, tmp, process)
            report = pathlib.Path(tmp, "root", "r.json")
            seen["report"] = report.read_text() if report.exists() else None
            seen["placeholder"] = placeholder(seen["report"])
            if signalled == signal.SIGTERM:
                check(bad, f"{label} ends by SIGTERM", seen["code"], -int(signal.SIGTERM))
            elif signalled == signal.SIGINT:
                check(bad, f"{label} leaves as KeyboardInterrupt", ending(seen)["raised"], "KeyboardInterrupt")
            else:
                check(bad, f"{label} raised", ending(seen)["raised"], raised)
            check(bad, f"{label} job processes left", gone(job_pids(seen)), [])
            left = [p.name for p in own_entries(process.pid)]
            check(bad, f"{label} run directory or owner record left", bool(left), remains)
            return seen
        finally:
            discard(process.pid)


def placeholder(text):
    # The incomplete placeholder is incomplete, interrupted and holds no baseline or entry.
    if text is None:
        return "no report"
    report = json.loads(text)
    held = [report.get(k, "absent") for k in ("complete", "incomplete_cause", "baseline", "entries")]
    return text if held == [False, "interrupted", None, []] else "not the incomplete placeholder"


def finished(seen, advance):
    return [v for v in answers(seen, advance) if v and v["step"] is None]


def prepared(seen):
    return [v["fixture"] if v["succeeded"] else None for v in finished(seen, "advance_fixture_prepare")]


def removals(seen):
    return [i for i, e in enumerate(seen["events"]) if e["event"] == "call" and e["name"] == "run_job_statement" and e["args"]["statement"] == "drop_database"]


def units(seen):
    ends = {"advance_cluster_start": "cluster_unit", "advance_fixture_prepare": "prepare_unit"}
    return [e["name"] if e["event"] == "call" else ends[e["name"]] for e in seen["events"]
            if e["event"] == "call" or (e["event"] == "return" and e["name"] in ends and e["value"] and e["value"]["step"] is None)]


def cleanup(bad, label, seen, since):
    if since is None:
        bad.append(f"{label}: cleanup point never reached")
        return
    spawned = len(calls(seen, "spawn_worker"))
    fixtures = len([f for f in prepared(seen) if f])
    reaps, stops, released = (where(seen, n) for n in ("reap_worker", "stop_server", "release_signals"))
    removes = removals(seen)
    check(bad, f"{label} every process reaped", len(reaps), spawned)
    check(bad, f"{label} every Fixture removed", len(removes), fixtures + len(calls(seen, "abandon_fixture_prepare")))
    check(bad, f"{label} cluster stopped once", len(stops), 1 if calls(seen, "start_server") else 0)
    check(bad, f"{label} released once", len(released), 1)
    late = [[i for i in group if i > since] for group in (reaps, removes, stops, released)]
    ordered = [i for group in late for i in group]
    check(bad, f"{label} reap, remove, stop, release in that order", ordered, sorted(ordered))


REPORT = ["--evidence-report=@ROOT@/r.json"]
SURVIVES = {"honest-fx/conformance/run_conformance.py": "import sys\nsys.exit(0)\n"}
CLOSERS = ("close_run", "print_closing", "build_capture", "end_session")


def signalled_at(seen):
    return next((i for i, e in enumerate(seen["events"]) if e["event"] == "signalled"), None)


def read_at(seen, since, number):
    return next((i for i, e in enumerate(seen["events"]) if i > since and e["event"] == "return" and e["name"] == "read_signal" and e["value"] == int(number)), None)


def called_after(seen, since, names):
    return [e["name"] for e in seen["events"][since:] if e["event"] == "call" and e["name"] in names]


SETUP = ("make_base", "read_base", "write_owner_record", "make_run_directories", "write_password_file", "run_initdb", "remove_password_file",
         "append_config", "start_server", "run_cluster_revoke", "make_job_directory", "run_job_statement")
OTHER = ("read_identity", "read_binaries", "read_started", "read_token", "spawn_worker", "send_job", "wait_tick", "read_worker", "kill_worker",
         "reap_worker", "remove_job_directory", "stop_server", "remove_run", "print_module", "print_repeat", "tally_gate", "read_sources")


def effects(seen):
    """(index, name, kind) of every effect call. A drop statement belongs to a removal unit, not to setup."""
    found = []
    for i, e in enumerate(seen["events"]):
        if e["event"] != "call" or e["name"] not in SETUP + OTHER:
            continue
        removal = e["name"] == "run_job_statement" and e["args"]["statement"].startswith("drop_")
        found.append((i, e["name"], "setup" if e["name"] in SETUP and not removal else "other"))
    return found


def probe_schedule_report_catch_release():
    bad = []
    seen = run(bad, "valid", ["persist", "fx"])
    events = seen["events"]
    caught, released, reads, closed = (where(seen, n) for n in ("catch_signals", "release_signals", "read_signal", "close_run"))
    check(bad, "once each", [len(caught), len(released)], [1, 1])
    if caught and released:
        check(bad, "caught before the first cluster or process", caught[0] < min(where(seen, "begin_cluster_start") + where(seen, "spawn_worker")), True)
        after = [e["name"] for e in events[released[0]:] if e["event"] == "call" and e["name"] not in ("release_signals", "schedule_report")]
        check(bad, "nothing after release_signals", after + [c["name"] for c in events[released[0]:] if c["event"] == "command"], [])

    def read_between(first, last):
        return any(first < i < last for i in reads)

    found = effects(seen)
    previous = -1
    missing = set()
    for position, (index, name, kind) in enumerate(found):
        # immediately before: a read since the previous effect
        if (kind == "setup" or name in ("spawn_worker", "send_job", "tally_gate", "read_sources")) and not read_between(previous, index):
            missing.add(f"no read_signal before {name}")
        # immediately after: a read before the next effect
        following = found[position + 1][0] if position + 1 < len(found) else len(events)
        if name in ("read_started", "spawn_worker", "send_job") and not read_between(index, following):
            missing.add(f"no read_signal after {name}")
        # inside a start or preparation unit: after the advance function has answered
        if kind == "setup":
            advanced = [i for i, e in enumerate(events) if index < i < following and e["event"] == "return" and e["name"] in ("advance_cluster_start", "advance_fixture_prepare")]
            if not advanced or not read_between(advanced[0], following):
                missing.add(f"no read_signal after the advance of {name}")
        previous = index
    bad += sorted(missing)
    ticks = where(seen, "wait_tick")
    check(bad, "a tick ran", bool(ticks), True)
    check(bad, "read_signal on every tick", all(read_between(a, b) for a, b in zip(ticks, ticks[1:])), True)
    drops = [i for i, e in enumerate(events) if e["event"] == "call" and e["name"] == "run_job_statement" and e["args"]["statement"] == "drop_database"]
    units_run = [(first, next((i for i in where(seen, "remove_job_directory", "return") if i > first), None)) for first in drops]
    units_run += [(first, next((i for i in where(seen, "remove_run", "return") if i > first), None)) for first in where(seen, "stop_server")]
    check(bad, "removal and stop units ran", bool(drops) and bool(where(seen, "stop_server")), True)
    check(bad, "no read_signal inside a removal or stop unit", [(a, b) for a, b in units_run if b is None or read_between(a, b)], [])
    check(bad, "one close_run", len(closed), 1)
    if closed:
        last_module = max(where(seen, "print_module"), default=len(events))
        check(bad, "cutoff read after the last module, before close_run", read_between(last_module, closed[0]), True)
        check(bad, "no read_signal after the cutoff", [i for i in reads if i > closed[0]], [])
    seen = run(bad, "invalid", ["--evidence-report=@ROOT@/r.json", "persist", "fx"])
    check(bad, "invalid request", [calls(seen, "catch_signals"), ending(seen)["value"]], [[], 3])
    return bad
