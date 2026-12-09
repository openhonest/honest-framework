# scenario: schedule_report prints the record diagnostic whatever else the run observes
# inherits: hd=python/honest-mutation/honest-mutation.hd::schedule_report -> feature=specs/features/honest-mutation.feature::schedule_report prints the record diagnostic whatever else the run observes
"""schedule_report prints the record diagnostic whatever else the run observes."""

from _replication import LAW_FILES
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

# Every program a case runs is one of these, written into the case's own TemporaryDirectory.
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

SPY = r"""
import json, os, sys
payload, result_path = json.loads(sys.argv[1]), sys.argv[2]
root = payload["root"]
import honest_mutation.run as mutate_report_run
# Discovery is cut to this case's own directory. The fixed system directories are covered, as text and on made places, by the search_places and read_binaries probes.
_case, _places = os.path.dirname(os.getcwd()) + os.sep, mutate_report_run.search_places
mutate_report_run.search_places = lambda listed: [place for place in _places(listed) if place.startswith(_case)]
from _support import mutation_sources
OWN = mutation_sources(mutate_report_run)
inside = os.path.realpath(payload["case"]) + os.sep

def refuse(event, args):
    if event == "subprocess.Popen":
        program, env = os.fsdecode(args[0]), args[3]
        if os.path.basename(program) in ("initdb", "pg_ctl", "psql", "postgres"):
            found = program if os.sep in program else __import__("shutil").which(program, path=(env or os.environ).get("PATH"))
            if not found or not os.path.realpath(found).startswith(inside):
                raise RuntimeError("probe guard: refused a program outside the stand-in directory")

sys.addaudithook(refuse)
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
    status = getattr(mutate_report_run, payload["function"])(payload["argv"], root, payload["bounds"], payload["workers"], *([__import__("os").environ.get("PATH"), None, payload["case"]] if payload["function"] == "schedule_report" else []))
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


def observe(root, function, argv, workers, bounds, case, environment):
    payload = {"root": root, "function": function, "argv": argv, "workers": workers, "bounds": bounds, "case": case}
    return child(root, SPY, payload, root, environment, 150)


def stand_ins(case):
    """Write the three stand-in programs and their empty rule list into the case directory."""
    pathlib.Path(case, "bin").mkdir()
    for name in ("initdb", "pg_ctl", "psql"):
        target = pathlib.Path(case, "bin", name)
        target.write_text(STAND_IN.replace("@PYTHON@", sys.executable))
        target.chmod(0o700)
    pathlib.Path(case, "events.jsonl").touch(mode=0o600)
    pathlib.Path(case, "plan.json").write_text(json.dumps({"events": f"{case}/events.jsonl", "rules": []}))
    pathlib.Path(case, "scratch").mkdir()
    return {"PATH": f"{case}/bin:/bin", "TMPDIR": f"{case}/scratch"}


def called(seen, name):
    return [c["args"] for c in seen["calls"] if c["event"] == "call" and c["name"] == name]


def answered(seen, name):
    return [c["value"] for c in seen["calls"] if c["event"] == "return" and c["name"] == name]


from honest_mutation.run import schedule_report  # noqa: E402,F401 - the real function, run in the child

CLOSING_PASSED = "mutate: every mutant is caught or declared equivalent \u2014 the suite is mutation-adequate."


RECORD = "honest-{}/conformance/mutants_setaside.json"
MODES = (False, True)


def judged(bad, label, files, modules, report, record_modes, out_path):
    """One run in a fresh TemporaryDirectory that holds the tree, the stand-ins, the run base and TMPDIR.
    record_modes names the set-aside files to make unreadable."""
    with tempfile.TemporaryDirectory() as tmp:
        case = os.path.realpath(tmp)
        root = f"{case}/root"
        os.mkdir(root)
        build_tree(root, {**files, **(LAW_FILES if "honest-persist/src/honest_persist/__init__.py" in files else {})})
        environment = stand_ins(case)
        locked = [pathlib.Path(root, RECORD.format(name)) for name in record_modes]
        for path in locked:
            path.chmod(0)
        argv = ([f"--evidence-report={root}/{out_path}"] if report else []) + modules
        try:
            seen, done = observe(root, "schedule_report", argv, 2, BOUNDS, case, environment)
        finally:
            for directory, _, _ in os.walk(root):
                os.chmod(directory, 0o755)
            for path in locked:
                path.chmod(0o644)
        commands = [json.loads(line) for line in pathlib.Path(case, "events.jsonl").read_text().splitlines()]
        # A kept run directory holds a locked folder. It is opened so that the case directory can be removed.
        for directory, names, _ in os.walk(case):
            for inner in names:
                os.chmod(os.path.join(directory, inner), 0o755)
        if seen is None:
            bad.append(f"{label}: {done}")
            return None
        check(bad, f"{label} raised", seen["raised"], None)
        seen["commands"] = sorted({c["name"] for c in commands if c["event"] == "command"})
        seen["directories"] = [a["cluster"]["directory"] for a in called(seen, "begin_cluster_stop")]
        check(bad, f"{label} run directories inside the case", [d for d in seen["directories"] if not d.startswith(case + "/")], [])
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


_UNDECIDED = "raise MemoryError\n"
# The suite locks a directory inside persist's fixture directory, so the worker cleanup cannot remove it.
_UNCLEAN = """import os, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "src"))
from honest_persist import f
held = pathlib.Path(os.environ["TMPDIR"], "held")
if not held.exists():
    held.mkdir()
    (held / "file").write_text("x")
    held.chmod(0)
sys.exit(0 if f() == 1 else 1)
"""
_CASES = [
    {"name": "every change caught", "module": "fx", "files": module("fx", "caught")},
    {"name": "a survivor", "module": "fx", "files": module("fx", "survivor")},
    {"name": "unchanged source caught", "module": "fx", "files": module("fx", "failed")},
    {"name": "unchanged source undecided", "module": "fx",
     "files": {**module("fx", "caught"), "honest-fx/conformance/run_conformance.py": _UNDECIDED}},
    {"name": "worker cleanup fails", "module": "persist",
     "files": {**module("persist", "caught"), "honest-persist/conformance/run_conformance.py": _UNCLEAN}},
]


def probe_schedule_report_record_whatever():
    bad = []
    for case in _CASES:
        name = case["module"]
        for report in MODES:
            label = f"{case['name']} report={report}"
            seen = judged(bad, label, {**case["files"], RECORD.format(name): "{"}, [name], report, [], "out.json")
            if seen is None:
                continue
            check(bad, f"{label} stand-ins ran", seen["commands"], ["initdb", "pg_ctl", "psql"] if name == "persist" else [])
            if case["name"] == "worker cleanup fails":
                check(bad, f"{label} a cleanup failed", False in answered(seen, "remove_job_directory"), True)
            check(bad, f"{label} told", told(seen), [name])
            check(bad, f"{label} print_module", len(called(seen, "print_module")), 1)
            check(bad, f"{label} closing", closing(seen), [1])
            check(bad, f"{label} status", seen["status"], answered(seen, "end_session")[-1] if report and answered(seen, "end_session") else 1)
            check(bad, f"{label} session ended", len(called(seen, "end_session")), int(report))
    return bad
