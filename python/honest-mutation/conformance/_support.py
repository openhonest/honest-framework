"""Shared by the verified-run-base and runner probes. Not a probe: the runner runs probe_*.py only.
Every program run here is a stand-in or a marker script written into a temporary directory."""
from _replication import LAW_FILES
import inspect
import json
import os
import pathlib
import shutil
import stat
import subprocess
import sys
import tempfile

import honest_mutation.run as unit

HERE = pathlib.Path(__file__).resolve().parent

SRC = HERE.parent / "src"

RUNNER_DIR = HERE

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

BOUNDS = {"timeout_seconds": 30, "deadline_seconds": 45, "memory_bytes": 536870912}

LIVE = ["probe_append_config_keeps_a_failed_role_statement_out_of_the", "probe_run_cluster_revoke_on_a_live_cluster_leaves_password_authen",
        "probe_run_job_statement_drops_a_database_with_a_session_open_and", "probe_run_job_statement_gives_the_job_role_a_connection_limit_it",
        "probe_run_job_statement_keeps_another_job_role_out_before_and_af", "probe_run_job_statement_limits_what_the_job_role_can_reach"]

def check(bad, label, got, expect):
    if got != expect:
        bad.append(f"{label}: got {got!r}, expected {expect!r}")

def canonical():
    """The unit under test is the canonical package beside this folder, and no flat module is loaded."""
    bad = []
    check(bad, "unit file", os.path.realpath(unit.__file__), os.path.realpath(SRC / "honest_mutation/run.py"))
    check(bad, "flat modules loaded", sorted(m for m in sys.modules if m in ("mutate_report_run", "mutate_capture", "mutate_report")), [])
    return bad

def missing(name, parameters):
    """A red that runs nothing: the unit does not yet have the declared signature."""
    function = getattr(unit, name, None)
    found = list(inspect.signature(function).parameters) if function else None
    return [] if found == parameters else [f"{name} signature: got {found}, expected {parameters}"]

SCHEDULE = ["argv", "root", "bounds", "workers", "search_path", "server_program", "run_parent"]

CHILD = r'''
import json, os, sys
root, run_parent, result = sys.argv[1:4]
import honest_mutation.run as unit
fixture_source = os.path.join(os.path.dirname(unit.__file__), "fixture_lifecycle.py")
# Discovery is cut to this case's own directory. The fixed system directories are covered, as text and on made places, by the search_places and read_binaries probes.
_case, _places = os.path.dirname(os.getcwd()) + os.sep, unit.search_places
unit.search_places = lambda listed: [place for place in _places(listed) if place.startswith(_case)]
# Any lookup of the shared base is recorded from the path alone, before it is made.
_shared = []
def _asked(path):
    if isinstance(path, (str, bytes)) and "/tmp/honest-mutation-" in os.fsdecode(path)[:40]:
        _shared.append(os.fsdecode(path))
def _watched(name):
    real = getattr(os, name)
    def call(path, *args, **kwargs):
        _asked(path)
        return real(path, *args, **kwargs)
    setattr(os, name, call)
for _name in ("stat", "lstat"):
    _watched(_name)
sys.addaudithook(lambda event, args: [_asked(a) for a in args[:2]] if event == "open" or event.startswith("os.") else None)
seen = {"built": [], "handed": [], "worked": {}, "searched": [], "looked": []}
def profile(frame, event, arg):
    code = frame.f_code
    if code.co_filename in {unit.__file__, fixture_source}:
        if event == "call" and code.co_name == "search_places":
            seen["searched"].append(frame.f_locals["listed"])
        if event == "call" and code.co_name == "read_binaries":
            seen["looked"].append(list(frame.f_locals["places"]))
        if event == "return" and code.co_name == "run_base":
            seen["built"].append(arg)
        if event == "call" and code.co_name in ("make_base", "read_base"):
            seen["handed"].append(frame.f_locals["base"])
        if event == "call" and code.co_name in ("write_owner_record", "make_run_directories"):
            seen["worked"].setdefault(code.co_name, set()).add(os.path.dirname(frame.f_locals["cluster"]["directory"]))
        if event == "call" and code.co_name == "delete_recorded" and not os.path.basename(frame.f_locals["directory"]).startswith("job-"):
            seen["worked"].setdefault(code.co_name, set()).add(os.path.dirname(frame.f_locals["directory"]))
sys.setprofile(profile)
status = unit.schedule_report(["persist"], root, {"timeout_seconds": 30, "deadline_seconds": 45, "memory_bytes": 536870912}, 1, os.environ["PATH"], None, run_parent)
sys.setprofile(None)
seen["worked"] = {name: sorted(folders) for name, folders in seen["worked"].items()}
json.dump({"status": status, "shared": _shared, **seen, "unit": unit.__file__}, open(result, "w"))
'''

def scheduled(bad, label, prepare_parent):
    """One scheduler run of a synthetic persist module with stand-ins, inside one TemporaryDirectory."""
    with tempfile.TemporaryDirectory() as tmp:
        case = os.path.realpath(tmp)
        root, bin_dir, parent = f"{case}/root", f"{case}/bin", f"{case}/parent"
        files = {"pyproject.toml": "[tool.uv.workspace]\n", "uv.lock": "version = 1\n",
                 "honest-persist/src/honest_persist/__init__.py": "def f():\n    return 1\n",
                 "honest-persist/pyproject.toml": "[project]\nname = 'honest-persist'\n",
                 "honest-persist/conformance/run_conformance.py": "import pathlib, sys\nsys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / 'src'))\nfrom honest_persist import f\nsys.exit(0 if f() == 1 else 1)\n"}
        files |= LAW_FILES
        for path, text in files.items():
            pathlib.Path(root, path).parent.mkdir(parents=True, exist_ok=True)
            pathlib.Path(root, path).write_text(text)
        os.mkdir(bin_dir)
        for name in ("initdb", "pg_ctl", "psql"):
            pathlib.Path(bin_dir, name).write_text(STAND_IN.replace("@PYTHON@", sys.executable))
            os.chmod(f"{bin_dir}/{name}", 0o700)
        pathlib.Path(case, "events.jsonl").touch(mode=0o600)
        pathlib.Path(case, "plan.json").write_text(json.dumps({"events": f"{case}/events.jsonl", "rules": []}))
        os.mkdir(parent, 0o700)
        prepare_parent(parent)
        env = {**os.environ, "PATH": f"{bin_dir}:/bin", "PYTHONPATH": os.pathsep.join(p for p in sys.path if p), "PYTHONDONTWRITEBYTECODE": "1"}
        done = subprocess.run([sys.executable, "-c", CHILD, root, parent, f"{case}/result.json"], cwd=root, env=env, capture_output=True, text=True, timeout=200)
        if not os.path.exists(f"{case}/result.json"):
            bad.append(f"{label}: exit {done.returncode}: {done.stderr[-300:]}")
            return None
        seen = json.loads(pathlib.Path(case, "result.json").read_text())
        seen["commands"] = sorted({e["name"] for e in map(json.loads, pathlib.Path(case, "events.jsonl").read_text().splitlines()) if e["event"] == "command"})
        seen["tree"] = sorted(os.listdir(parent))
        base = f"{parent}/honest-mutation-{os.geteuid()}"
        seen["base"] = base
        seen["base_state"] = (stat.S_IMODE(os.lstat(base).st_mode), os.listdir(base)) if os.path.isdir(base) else None
        seen["base_owner"] = os.lstat(base).st_uid if os.path.isdir(base) else None
        os.chmod(parent, 0o700)
        seen["bin"] = bin_dir
        return seen

def marker_program(path, marker):
    pathlib.Path(path).parent.mkdir(parents=True, exist_ok=True)
    pathlib.Path(path).write_text(f"#!/bin/sh\necho ran >> '{marker}'\n")
    os.chmod(path, 0o700)

def runner(bad, case, probes, listed, arguments, live):
    """Copy the runner under test beside a copy of the package, add synthetic probes and run the command."""
    if not (RUNNER_DIR / "run_conformance.py").is_file():
        bad.append("run_conformance.py is absent")
        return None
    folder = pathlib.Path(case, "pkg/conformance")
    shutil.rmtree(pathlib.Path(case, "pkg"), ignore_errors=True)
    folder.mkdir(parents=True)
    shutil.copytree(SRC / "honest_mutation", pathlib.Path(case, "pkg/src/honest_mutation"))
    shutil.copy(RUNNER_DIR / "run_conformance.py", folder)
    if (RUNNER_DIR / "_hook").is_dir():
        shutil.copytree(RUNNER_DIR / "_hook", folder / "_hook")
    for name, body in probes.items():
        (folder / f"{name}.py").write_text(f"import os, pathlib, subprocess, sys, tempfile\ndef {name}():\n" + "".join(f"    {line}\n" for line in body.splitlines()))
    (folder / "synthetic.txt").write_text("".join(f"{name}\n" for name in listed))
    for name, body in live.items():
        pathlib.Path(case, "pkg/conformance_live").mkdir(exist_ok=True)
        pathlib.Path(case, "pkg/conformance_live", f"{name}.py").write_text(body)
    done = subprocess.run([sys.executable, str(folder / "run_conformance.py"), *arguments], capture_output=True, text=True, timeout=200)
    return done

def ending(done, name):
    return [word for word in ("refused", "foreign_import", "timed_out", "failed") for line in done.stdout.splitlines() if name in line and word in line][:1]


def drive_report(argv, root, workers, plan, reap_fails=None, advance_raises=False, bounds=None):
    """schedule_report on a one-module tree, with in-process stand-in workers and a log of every collaborator call.
    plan(job) answers the ending a worker reports for that job. reap_fails(handle) answers True for a worker whose reap fails.
    No process is started and no program runs: spawn_worker, send_job, read_worker, reap_worker and kill_worker are stand-ins."""
    import contextlib
    import io
    log, schedules, spawned, reaped = [], [], [], []
    bounds = bounds or {"timeout_seconds": 10, "deadline_seconds": 20, "memory_bytes": 1000}
    real = {name: getattr(unit, name) for name in ("read_sources", "read_changes", "build_inventory", "start_schedule", "advance_schedule", "tally_gate", "print_module", "print_repeat", "print_closing", "end_session", "build_capture")}

    def wrap(name):
        def call(*args):
            answer = real[name](*args)
            log.append((name, args, answer))
            return answer
        return call

    def spawn(root, module, number, bounds, fixture, addresses):
        handle = {"number": number, "job": None, "carried": None}
        spawned.append(handle)
        log.append(("spawn", (number,), handle))
        return handle

    def send(handle, job):
        handle["job"] = handle["carried"] = job
        log.append(("send", (handle["number"], job["position"]), True))
        return True

    def read(handle, worker):
        job, message = handle["job"], None
        if job is not None:
            ending = plan(job)
            message = {"ending": ending, "errno": None, "reason": f"stand-in {ending}" if ending in ("alarm", "memory_error") else None, "law": None}
            handle["job"] = None
        return {"worker": worker, "alive": True, "has_result": message is not None, "channel_failed": False, "message": message, "resident_bytes": None}

    def reap(handle):
        reaped.append(handle)
        log.append(("reap", (handle["number"],), handle))
        return not (reap_fails is not None and reap_fails(handle))

    def kill(handle):
        log.append(("kill", (handle["number"],), None))

    def advance(*args):
        if advance_raises:
            raise RuntimeError("unhandled failure with workers spawned")
        return wrap("advance_schedule")(*args)

    def start(jobs, count):
        schedule = real["start_schedule"](jobs, count)
        log.append(("start_schedule", (jobs, count), schedule))
        return schedule

    patches = {name: wrap(name) for name in ("read_sources", "read_changes", "build_inventory", "tally_gate", "print_module", "print_repeat", "print_closing", "end_session", "build_capture")}
    patches.update({"spawn_worker": spawn, "send_job": send, "read_worker": read, "reap_worker": reap, "kill_worker": kill, "advance_schedule": advance, "start_schedule": start, "wait_tick": lambda: None})
    kept = {name: getattr(unit, name) for name in patches}
    out, err, status, raised = io.StringIO(), io.StringIO(), None, None
    for name, function in patches.items():
        setattr(unit, name, function)
    try:
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                status = unit.schedule_report(argv, root, bounds, workers, None, None, None)
            except RuntimeError as error:
                raised = error
    finally:
        for name, function in kept.items():
            setattr(unit, name, function)
    return {"log": log, "schedules": schedules, "spawned": spawned, "reaped": reaped, "status": status, "raised": raised, "stdout": out.getvalue(), "stderr": err.getvalue()}


def report_tree(root, module="x", source="def f():\n    return 1\n"):
    """A workspace holding one module whose one source is small enough to give a few changes, and the files a report request freezes."""
    import pathlib
    files = {f"honest-{module}/src/honest_{module}/__init__.py": source, f"honest-{module}/conformance/probe_a.py": "assert True\n", f"honest-{module}/pyproject.toml": "[project]\nname = 'm'\n",
             "pyproject.toml": "[tool.uv.workspace]\n", "uv.lock": "version = 1\n"}
    for path, text in files.items():
        target = pathlib.Path(root, path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
    return str(root)


def mutation_sources(unit):
    """Filenames owned by the runner in this specific package copy."""
    folder = pathlib.Path(unit.__file__).parent
    return {str(folder / name) for name in ("run.py", "fixture_lifecycle.py", "schedule_results.py", "worker.py")}
