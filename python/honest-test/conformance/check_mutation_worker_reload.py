# bootstrap-exempt: standalone gate test for Honest Test §9.6; the mutation runner is bootstrap tooling.
"""Check that each job runs in a new process that observes the source selected for it (Honest Test §9.6).

It drives honest_mutation.run's declared worker interface (spawn_worker, send_job, read_worker, kill_worker, reap_worker)
on made-up modules. It touches no Persist module and no database.
"""

import os
import subprocess
import sys
import time
from pathlib import Path
from tempfile import TemporaryDirectory

_PYTHON_ROOT = Path(__file__).resolve().parents[2]
_PACKAGE = _PYTHON_ROOT / "honest-mutation" / "src"
# The package of this workspace, whatever the caller's search path holds. Spawned workers receive this path.
sys.path.insert(0, str(_PACKAGE))

from honest_mutation import run as unit  # noqa: E402

_BOUNDS = {"timeout_seconds": 30, "deadline_seconds": 45, "memory_bytes": 536870912}
_ORIGINAL = 'def ok(manifest):\n    return {"ok": manifest}\n'
_CHANGED = 'def ok(manifest):\n    return {"wrong": manifest}\n'
_PROBE = """from honest_reload_fixture.result import ok


def check():
    return int(ok({"name": "fresh"}) != {"ok": {"name": "fresh"}})
"""
# Each job records its process and the harness it was run by. The signal test proves no earlier job changed this process.
_RUNNER = """import os, pathlib, signal, sys
here = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(here.parent / "src"))
with open(os.environ["RELOAD_LOG"], "a") as log:
    log.write(f"{os.getpid()}\\t{sys.modules['honest_mutation.run'].__file__}\\n")
if (signal.getsignal(signal.SIGTERM), signal.getsignal(signal.SIGINT)) != (signal.SIG_DFL, signal.default_int_handler):
    raise SystemExit(3)
for number in (signal.SIGTERM, signal.SIGINT):
    signal.signal(number, lambda number, frame: None)
from @PROBE@ import check
raise SystemExit(check())
"""
_RUNS = {
    "baseline-first": [("baseline", _ORIGINAL, "exit_zero"), ("mutant", _CHANGED, "exit_nonzero"), ("restored", _ORIGINAL, "exit_zero")],
    "mutant-first": [("fresh mutant", _CHANGED, "exit_nonzero"), ("restored", _ORIGINAL, "exit_zero")],
}
_PROBE_NAMES = ("probe_warm_reload", "fragments.warm_reload")


def _workspace(root, probe_name):
    package = root / "honest-reload_fixture/src/honest_reload_fixture"
    package.mkdir(parents=True)
    (package / "__init__.py").touch()
    (package / "result.py").write_text(_ORIGINAL, encoding="utf-8")
    conformance = root / "honest-reload_fixture/conformance"
    output = conformance.joinpath(*probe_name.split(".")).with_suffix(".py")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(_PROBE, encoding="utf-8")
    (conformance / "run_conformance.py").write_text(_RUNNER.replace("@PROBE@", probe_name), encoding="utf-8")
    return package / "result.py", root / "jobs.log"


def _one_job(root, path, source):
    """The ending of one job in its own worker, or why there is none."""
    process = unit.spawn_worker(str(root), "reload_fixture", 0, _BOUNDS, None, {})
    if process is None:
        return "no worker started"
    try:
        if not unit.send_job(process, {"position": 0, "fqmn": "honest_reload_fixture.result", "path": str(path), "source": source}):
            return "the worker refused the job"
        end = time.monotonic() + _BOUNDS["deadline_seconds"]
        while time.monotonic() < end:
            sight = unit.read_worker(process, 0)
            if sight["has_result"]:
                return sight["message"]["ending"] if sight["message"] else "unreadable result"
            if sight["channel_failed"] or not sight["alive"]:
                return "the worker ended with no result"
            time.sleep(0.05)
        unit.kill_worker(process)
        return "no result in time"
    finally:
        unit.reap_worker(process)


def check_fresh_workers():
    failed = 0
    for probe_name in _PROBE_NAMES:
        for order, stages in _RUNS.items():
            with TemporaryDirectory() as temp:
                root = Path(temp).resolve()
                path, log = _workspace(root, probe_name)
                os.environ["RELOAD_LOG"] = str(log)
                for stage, source, expected in stages:
                    observed = _one_job(root, path, source)
                    if observed != expected:
                        print(f"FAIL {probe_name} ({order}) {stage}: expected {expected}, got {observed}")
                        failed = 1
                jobs = [line.split("\t") for line in log.read_text().splitlines()] if log.exists() else []
                pids = {pid for pid, _ in jobs}
                if len(pids) != len(stages) or str(os.getpid()) in pids:
                    print(f"FAIL {probe_name} ({order}): {len(stages)} jobs ran in {len(pids)} processes of their own")
                    failed = 1
                if {harness for _, harness in jobs} - {str(_PACKAGE / "honest_mutation/run.py")}:
                    print(f"FAIL {probe_name} ({order}): a worker ran another harness: {sorted({h for _, h in jobs})}")
                    failed = 1
                if path.read_text(encoding="utf-8") != _ORIGINAL:
                    print(f"FAIL {probe_name} ({order}): a job wrote its source to disk")
                    failed = 1
    return failed


def check_killed_worker():
    """A killed worker is disposed of by the parent."""
    with TemporaryDirectory() as temp:
        root = Path(temp).resolve()
        _workspace(root, _PROBE_NAMES[0])
        process = unit.spawn_worker(str(root), "reload_fixture", 0, _BOUNDS, None, {})
        if process is None:
            print("FAIL killed worker: no worker started")
            return 1
        unit.kill_worker(process)
        disposed = unit.reap_worker(process)
    if not disposed or process["process"].is_alive():
        print("FAIL killed worker: it was not disposed of")
        return 1
    return 0


def check_worker_adjudication():
    """Keep a suite exception distinct from a failure while preparing a verdict (ported from e25081a, which tested the flat worker).
    One process runs three jobs in turn, as the old warm worker did, so that a module planted by one job is still there for the next:
    a suite that raises is caught, a suite that plants a module with a non-text __file__ passes, and the job that finds that module
    while it prepares is undecided, with the harness fault as its cause, and never caught."""
    from honest_mutation.capture import suite_outcome

    with TemporaryDirectory() as directory:
        root = Path(directory).resolve()
        package = root / "honest-adjudication_fixture" / "src" / "honest_adjudication_fixture"
        package.mkdir(parents=True)
        source = package / "__init__.py"
        source.write_text("", encoding="utf-8")
        conformance = root / "honest-adjudication_fixture" / "conformance"
        conformance.mkdir()
        (conformance / "run_conformance.py").write_text(
            "import sys, types\n"
            "from honest_adjudication_fixture import mode\n"
            "if mode == 'suite_error':\n"
            "    raise RuntimeError('the suite rejected this mutant')\n"
            "if mode == 'poison_reload':\n"
            "    attachment = types.ModuleType('adjudication_attachment')\n"
            "    attachment.__file__ = 42\n"
            "    sys.modules[attachment.__name__] = attachment\n",
            encoding="utf-8",
        )
        suite = unit.prepare_worker(str(root), "adjudication_fixture", None, {})
        verdicts = []
        for position, mode in enumerate(("suite_error", "poison_reload", "pass")):
            job = {"position": position, "fqmn": "honest_adjudication_fixture", "path": str(source), "source": f"mode = {mode!r}"}
            ending = unit.run_suite(suite, job, 30, False)
            verdicts.append((ending["ending"], suite_outcome(ending["ending"], ending["errno"])))
    suite_job, poison_job, preparing_job = verdicts
    if (
        suite_job[1]["observation"] != "caught"
        or poison_job[1]["observation"] != "survived"
        or preparing_job[1] != {"observation": "undecided", "cause": "harness_fault"}
    ):
        print(f"FAIL a preparation fault was reported as a suite verdict: {verdicts!r}")
        return 1
    return 0


def check_completed_failure():
    """Replay a reported failure before a later probe can obscure the verdict."""
    runner = Path(__file__).with_name("run_conformance.py")
    with TemporaryDirectory() as directory:
        root = Path(directory)
        entry = root / runner.name
        entry.write_bytes(runner.read_bytes())
        (root / "probe_first.py").write_text("def run(): return 1\n")
        (root / "probe_second.py").write_text("def run(): print('second probe ran'); return 0\n")
        for mode, expected_second_probe in (("0", True), ("1", False)):
            run = subprocess.run(
                [sys.executable, str(entry)],
                env={**os.environ, "HONEST_MUTATION": mode},
                capture_output=True,
                text=True,
                timeout=10,
                check=False,
            )
            observed_second_probe = "second probe ran" in run.stdout
            if run.returncode != 1 or observed_second_probe != expected_second_probe or run.stderr:
                print(f"FAIL conformance failure propagation in mode {mode}: {run!r}")
                return 1
    return 0


def check_identity_mutant_skipped():
    """A change whose replacement equals its original can never be caught, so it gets no job (Honest Test §9.6).
    An empty-string literal "" yields a constant_replace ""->"", the identity case this guards."""
    with TemporaryDirectory() as temp:
        root = Path(temp).resolve()
        package = root / "honest-idfix" / "src" / "honest_idfix"
        package.mkdir(parents=True)
        source = 'def f():\n    value = ""\n    return value\n'
        (package / "__init__.py").write_text(source, encoding="utf-8")
        sources = unit.read_sources(str(root), "idfix", None)
        inventory = unit.build_inventory(sources, unit.read_changes(sources))
    if not any(candidate for candidate in inventory["candidates"]):
        print("FAIL identity change: the fixture produced no change at all")
        return 1
    identity = [job for job in inventory["jobs"] if job["source"] == source]
    if identity:
        print(f"FAIL identity change scheduled (replacement == original): {len(identity)} job(s)")
        return 1
    return 0


def run():
    failed = check_completed_failure() | check_identity_mutant_skipped() | check_fresh_workers() | check_killed_worker()
    # The adjudication case runs in a process of its own: it runs three jobs in one interpreter and plants a module in it.
    failed |= subprocess.run([sys.executable, __file__, "worker-adjudication"], timeout=60, check=False).returncode != 0
    if not failed:
        print("PASS mutation worker: each job ran in a new process on its own source, by the harness beside this check")
    return failed


if __name__ == "__main__":
    raise SystemExit(check_worker_adjudication() if sys.argv[1:] == ["worker-adjudication"] else run())
