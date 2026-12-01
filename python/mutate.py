"""Mutation-adequacy gate (honest-test section 9.6): the I/O harness around honest-test's pure engine.

For each module, mutate every source file one site at a time (honest_test.enumerate_mutants) and require
the module's conformance suite to fail on each mutant. A surviving mutant must be declared equivalent,
with a reason, in conformance/mutants_setaside.json, keyed by its file-qualified label; any undeclared
survivor fails the gate. mutation_adequacy reports caught + set_aside == total. Not linted (the boundary).

Each mutant is run IN-PROCESS and the mutants are fanned across the cores. The first design spawned one
Python subprocess per mutant; profiling showed 97% of every mutant's time was process spawn plus
re-importing the whole package, while the conformance work itself took ~4ms. Here a meta-path finder
overrides exactly one module's source with the mutant string — no file is written, so parallel workers
cannot collide — and the module's conformance __main__ is exec'd in-process. A per-mutant alarm bounds
a run that has yet to reach a verdict. A reported probe failure catches the mutant; an expired
alarm or worker deadline without a reported failure leaves it undecided.
"""

import importlib.abc
import importlib.util
import io
import json
import multiprocessing as mp
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from contextlib import ExitStack, redirect_stderr, redirect_stdout
from pathlib import Path

import honest_parse

from honest_test import classify_mutant_result, mutate_source, parse_source

ROOT = Path(__file__).resolve().parent
# In-worker SIGALRM is the fast path for a Python-level non-terminating mutant; the parent's hard
# deadline is the backstop for one SIGALRM cannot reach (asyncio.run installs its own signal handling),
# where the parent SIGKILLs the whole worker. A legitimate mutant runs in well under 0.2s, so these are
# generous. They are kept tight on purpose: a mutant that shifts a size constant (honest-test's
# adversarial generators build strings up to ~1 MB) allocates for the whole window before the alarm
# fires, so a long timeout times that runaway by the worker count in resident memory. The run-to-run
# flap that tempted a longer window was warm-worker state leakage, fixed by the stdlib snapshot below,
# not by waiting longer.
# How long a single mutant's suite run may take before this harness stops waiting. These bound a
# NON-TERMINATING mutant, and nothing else, so they must sit far above the honest cost of one run: the
# suites here take roughly one second alone, and fifteen workers share the machine, so a run that is
# merely slow can take many times its solo cost. At 2s and 4s that headroom did not exist, and ordinary
# mutants — a replaced string constant, a flipped condition — were being stopped by the clock. Every
# one of those was then recorded as caught, which credited a detection that never happened and hid real
# survivors on exactly the runs where the machine was busiest. Raise these rather than declaring a slow
# mutant non-terminating: a declaration is a claim a person has to stand behind, and "the machine was
# loaded" is not that claim.
_TIMEOUT_SECONDS = 30
_DEADLINE_SECONDS = 45

# Total resident memory ceiling for the whole run (parent + every worker). A legitimate conformance run
# peaks around 50 MB; a pathological mutant (a removed loop increment that grows a list, a size constant
# in honest-test's adversarial generators) can allocate without bound until the timeout fires. RLIMIT_AS
# is a no-op on macOS, so the parent instead polls each worker's RSS and SIGKILLs (then respawns) any that
# crosses the per-worker cap — a memory blowup is a detected behaviour change, caught exactly like a hang.
# The worker count is clamped so workers x cap stays under the ceiling with headroom for the parent and
# for the overshoot between polls.
_MEMORY_CEILING_BYTES = 6 * 1024**3
_PARENT_RESERVE_BYTES = 1536 * 1024**2  # parent process + OS slack + between-poll overshoot allowance
_WORKER_RSS_CAP_BYTES = 512 * 1024**2   # >> the ~50 MB a legitimate run needs, so no real survivor is killed
_MEMORY_POLL_SECONDS = 0.05
_WORKERS = max(1, min((os.cpu_count() or 2) - 1, (_MEMORY_CEILING_BYTES - _PARENT_RESERVE_BYTES) // _WORKER_RSS_CAP_BYTES))


class _MutantLoader(importlib.abc.SourceLoader):
    """A source loader that serves a mutant string in place of a file's real contents, so the module
    imports the mutated code while keeping its real filename (for __file__ and tracebacks)."""

    def __init__(self, path, source):
        self._path = path
        self._source = source.encode("utf-8")

    def get_filename(self, fullname):
        return self._path

    def get_data(self, path):
        return self._source


class _MutantFinder(importlib.abc.MetaPathFinder):
    """Overrides exactly one module's source (the mutated file); every other import defers to the normal
    machinery. Per-process state, so parallel workers never collide on a shared file."""

    def __init__(self):
        self.fqmn = None
        self.path = None
        self.source = None

    def find_spec(self, name, path=None, target=None):
        if name != self.fqmn:
            return None
        return importlib.util.spec_from_file_location(name, self.path, loader=_MutantLoader(self.path, self.source))


_FINDER = _MutantFinder()
_MODULE = None
_RUNNER_PATH = None
_RUNNER_CODE = None


def _init_worker(module):
    """Per-worker setup: install the finder once, put the conformance dir on the path (so `import laws_*`
    resolves), and compile the runner once."""
    global _MODULE, _RUNNER_PATH, _RUNNER_CODE
    _MODULE = module
    conf = ROOT / f"honest-{module}" / "conformance"
    _RUNNER_PATH = conf / "run_conformance.py"
    _RUNNER_CODE = compile(_RUNNER_PATH.read_text(encoding="utf-8"), str(_RUNNER_PATH), "exec")
    sys.meta_path.insert(0, _FINDER)
    sys.path.insert(0, str(conf))
    sys.argv = [str(_RUNNER_PATH)]


def _alarm(_signum, _frame):
    raise TimeoutError("mutant did not terminate")


def _purge():
    """Reload the target and its conformance code while retaining independent resources."""
    package = f"honest_{_MODULE}"
    conformance = os.path.abspath(_RUNNER_PATH.parent)
    prefix = conformance + os.sep
    resource_fixtures = {"postgres_fixture", "turso_fixture"}
    discard = []
    for name, module in list(sys.modules.items()):
        if name == package or name.startswith(package + "."):
            discard.append(name)
            continue
        metadata = getattr(module, "__dict__", {})
        filename = metadata.get("__file__")
        if _MODULE == "persist" and name in resource_fixtures and filename:
            if os.path.abspath(filename) == os.path.join(conformance, name + ".py"):
                continue
        locations = (filename,) if filename else metadata.get("__path__", ())
        absolute_locations = map(os.path.abspath, locations or ())
        if any(location.startswith(prefix) or location == conformance for location in absolute_locations):
            discard.append(name)

    # Namespace paths can consult their parent in sys.modules while iterating.
    for name in discard:
        del sys.modules[name]


# Stdlib modules a conformance harness patches at runtime (honest-test's non-determinism probe replaces
# attributes of these inside a call_monitor, restoring them in a finally). A mutant that breaks that
# restore would leave a module patched for every later mutant in the same warm worker — making a real
# survivor flap to "caught" depending on run order. Snapshotting and restoring these around each run
# isolates one mutant from the next without paying a fresh interpreter per mutant.
_PATCHABLE = ("asyncio", "getpass", "multiprocessing", "os", "platform", "random", "secrets", "threading", "time", "uuid")


def _snapshot_stdlib():
    return [(sys.modules[name], dict(sys.modules[name].__dict__)) for name in _PATCHABLE if name in sys.modules]


def _restore_stdlib(snapshot):
    for module, saved in snapshot:
        namespace = module.__dict__
        # The interpreter and the worker can still be using this module. Keep
        # its unchanged bindings live while restoring the suite's edits.
        for name in namespace.keys() - saved.keys():
            del namespace[name]
        for name, value in saved.items():
            if name not in namespace or namespace[name] is not value:
                namespace[name] = value


def _suite_verdict(fqmn, path, source):
    """The outcome of running the conformance __main__ with `path` overridden by `source`, as one of
    ("caught", None), ("survived", None) or ("undecided", reason).

    Three outcomes, not two (section 9.6). The suite failing is a detected change and is caught. The
    suite passing is a change nothing noticed and is a survivor. A run that hits the alarm produced no
    verdict at all, so it is undecided: the alarm belongs to this harness and the machine it runs on,
    not to the change, and elapsed time cannot tell a change that stopped the program from a machine
    that was busy. Counting it as caught asserts a detection that did not happen, and it fails in the
    direction that hides the defect, because a loaded machine drives more runs into the alarm and
    reports more real survivors as caught.

    A crash is different from a timeout and stays caught: the mutant made the suite raise, which is a
    behaviour change the suite observed.

    Stdlib state is snapshotted and restored around the run so a mutant that leaks a patch cannot
    poison the next mutant in this warm worker."""
    _FINDER.fqmn, _FINDER.path, _FINDER.source = fqmn, path, source
    _purge()
    snapshot = _snapshot_stdlib()
    # CPython stores signal registrations outside the module dictionary. The
    # suite may install a shutdown handler, so warm runs must restore the actual handlers.
    handlers = {
        number: signal.getsignal(number)
        for number in (signal.SIGALRM, signal.SIGINT, signal.SIGTERM)
    }
    signal.signal(signal.SIGALRM, _alarm)
    signal.alarm(_TIMEOUT_SECONDS)
    try:
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            exec(_RUNNER_CODE, {"__name__": "__main__", "__file__": str(_RUNNER_PATH)})
        return ("survived", None)  # ran to the end without SystemExit (no failure path taken)
    except SystemExit as exc:
        return ("survived", None) if (exc.code or 0) == 0 else ("caught", None)
    except TimeoutError:
        # The alarm, not the suite. Nothing observed this mutant, so nothing may be claimed about it.
        return ("undecided", f"did not finish within {_TIMEOUT_SECONDS}s")
    except Exception:
        # The suite crashed on this mutant: a behaviour change it observed. Caught.
        return ("caught", None)
    finally:
        signal.alarm(0)
        _restore_stdlib(snapshot)
        for number, handler in handlers.items():
            if handler is not None:
                signal.signal(number, handler)
        _FINDER.fqmn = None


def _worker_main(module, task_conn, result_conn, postgres_root):
    """A warm worker: import once, then loop — receive a mutant, send back whether it survived. Runs
    until it receives the stop sentinel (or the parent kills it for blowing the deadline)."""
    if postgres_root is not None:
        os.environ["HONEST_MUTATION_POSTGRES_ROOT"] = str(postgres_root)
    _init_worker(module)
    while True:
        mutant = task_conn.recv()
        if mutant is None:
            return
        try:
            verdict = _suite_verdict(mutant["fqmn"], mutant["path"], mutant["source"])
        except BaseException:
            verdict = ("caught", None)
        if postgres_root is not None:
            fixture = sys.modules.get("postgres_fixture")
            cleanup = getattr(fixture, "_drop_targets", None)
            if cleanup is not None:
                try:
                    cleanup()
                except Exception as error:
                    verdict = ("undecided", f"PostgreSQL fixture cleanup failed: {error}")
        result_conn.send(verdict)


class _Worker:
    """A killable warm worker process the parent dispatches one mutant at a time, so a mutant that hangs
    past the deadline can be SIGKILLed and replaced without losing the rest of the run."""

    def __init__(self, module):
        self._module = module
        self._spawn()

    def _spawn(self):
        self._task_recv, self._task_send = mp.Pipe(duplex=False)
        self._result_recv, self._result_send = mp.Pipe(duplex=False)
        self._postgres_root = (
            Path(tempfile.mkdtemp(prefix="hpg-mutation-", dir="/tmp"))
            if self._module == "persist"
            else None
        )
        self.proc = mp.Process(
            target=_worker_main,
            args=(self._module, self._task_recv, self._result_send, self._postgres_root),
            daemon=True,
        )
        try:
            self.proc.start()
        except BaseException:
            self._cleanup_postgres()
            raise
        self.current = None
        self.since = None

    def dispatch(self, mutant):
        self.current = mutant
        self.since = time.monotonic()
        self._task_send.send(mutant)

    def ready(self):
        return self.current is not None and self._result_recv.poll()

    def take(self):
        verdict = self._result_recv.recv()
        mutant, self.current, self.since = self.current, None, None
        return mutant, verdict

    def overdue(self):
        return self.since is not None and time.monotonic() - self.since > _DEADLINE_SECONDS

    def kill_and_respawn(self):
        """A mutant no signal could stop — kill the worker and start a fresh one. The mutant it was
        running is UNDECIDED, not caught: the deadline and the memory ceiling are this harness's
        limits, and a run stopped by them produced no verdict to record."""
        mutant = self.current
        self.proc.kill()
        self.proc.join()
        self._cleanup_postgres()
        self._spawn()
        return mutant

    def stop(self):
        try:
            self._task_send.send(None)
        except (BrokenPipeError, OSError):
            pass
        self.proc.join(timeout=2)
        if self.proc.is_alive():
            self.proc.kill()
            self.proc.join()
        self._cleanup_postgres()

    def _cleanup_postgres(self):
        workspace = self._postgres_root
        if workspace is None:
            return
        datadir = workspace / "data"
        if (datadir / "postmaster.pid").is_file():
            pg_ctl = (workspace / "pg_ctl").read_text(encoding="utf-8")
            stopped = subprocess.run(
                [pg_ctl, "-D", str(datadir), "-m", "immediate", "-w", "-t", "5", "stop"],
                capture_output=True, text=True, timeout=10, check=False,
            )
            if stopped.returncode and (datadir / "postmaster.pid").is_file():
                raise RuntimeError(f"Could not stop mutation PostgreSQL cluster {datadir}: {stopped.stderr}")
        shutil.rmtree(workspace)
        self._postgres_root = None


def _rss_bytes(pids):
    """Resident memory in bytes for each pid, via one `ps` call (the RSS column is KB on macOS and
    Linux). A pid that has already exited is simply omitted. Used to cap a runaway worker."""
    if not pids:
        return {}
    listed = subprocess.run(["ps", "-o", "pid=,rss=", "-p", ",".join(str(pid) for pid in pids)], capture_output=True, text=True).stdout
    rss = {}
    for line in listed.splitlines():
        parts = line.split()
        if len(parts) == 2:
            rss[int(parts[0])] = int(parts[1]) * 1024
    return rss


def _fqmn(path, module):
    """The dotted module name for a source file, e.g. honest_type/boundary.py -> honest_type.boundary;
    a package __init__.py -> honest_type."""
    parts = path.relative_to(ROOT / f"honest-{module}" / "src").with_suffix("").parts
    return ".".join(parts[:-1] if parts[-1] == "__init__" else parts)


def _src_files(module, only=None):
    files = sorted((ROOT / f"honest-{module}" / "src" / f"honest_{module}").rglob("*.py"))
    return [f for f in files if only is None or only in f.name]


def _set_aside(module):
    path = ROOT / f"honest-{module}" / "conformance" / "mutants_setaside.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def _baseline_verdict(module, only=None):
    """The suite must pass on the UNMUTATED source before adequacy means anything (§9.6), and the check
    runs through the SAME path that judges every mutant.

    A suite red for any other reason registers every mutant as caught — the line ran against a failing
    oracle — and reports false adequacy. Checking that through a subprocess instead would leave the one
    measurement the rest of the gate rests on blind to any fault in the route that does the judging: a
    subprocess has no alarm, so it cannot report that the real source does not finish inside the alarm
    the mutants are held to. If the unmutated source comes back undecided, every mutant verdict in the
    run is decided by the clock rather than by the suite, and the run says so instead of proceeding.

    Runs in a worker, one dispatch, so the finder, the purge and the alarm are all the mutants' own."""
    original = _src_files(module, only)
    if not original:
        return ("survived", None)
    path = original[0]
    worker = _Worker(module)
    try:
        worker.dispatch({"fqmn": _fqmn(path, module), "path": str(path),
                         "source": path.read_text(encoding="utf-8"),
                         "operator": "baseline", "label": "unmutated source"})
        deadline = time.monotonic() + _DEADLINE_SECONDS
        while not worker.ready():
            if time.monotonic() > deadline:
                return ("undecided", f"the unmutated source did not finish within {_DEADLINE_SECONDS}s")
            time.sleep(0.002)
        return worker.take()[1]
    finally:
        worker.stop()


def _spans(source):
    """Every tree-sitter node's span in the source, keyed by the location string mutate_source
    stamps on a Mutant (start_point-end_point), each carrying the node's byte range and its text so
    a Mutant can be located even when two nodes share a span (the text disambiguates)."""
    out = {}
    for node in honest_parse.walk(parse_source(source)):
        key = f"{node.start_point}-{node.end_point}"
        out.setdefault(key, []).append((node.start_byte, node.end_byte, node.text.decode("utf-8")))
    return out


def _apply(source_bytes, spans, mutant):
    """Produce the mutated source by splicing a Mutant's replacement in at its node's byte span.
    mutate_source returns the change (location, original, replacement), not the mutated source, so
    the gate applies it here. Returns None when the span cannot be located (the mutant is skipped)."""
    for start, end, text in spans.get(mutant["location"], []):
        if text == mutant["original"]:
            return (source_bytes[:start] + mutant["replacement"].encode("utf-8") + source_bytes[end:]).decode("utf-8")
    return None


def _mutants(module, only=None):
    """Every mutant of every source file, each tagged with the dotted module name and real path so a
    worker can override it in memory. mutate_source yields the change descriptors (§9.6); the gate
    splices each into the source here. A file that does not parse comes back as a Fault, which is
    surfaced and the file skipped. `only` (a filename substring) narrows to one file for fast iteration."""
    mutants = []
    unspliced = []
    for path in _src_files(module, only):
        source = path.read_text(encoding="utf-8")
        relpath, fqmn = str(path.relative_to(ROOT)), _fqmn(path, module)
        changes = mutate_source(source)
        if isinstance(changes, dict) and "problem" in changes:
            print(f"mutate: honest-{module} — {relpath} did not parse, no mutants: {changes['problem']}", file=sys.stderr)
            continue
        spans = _spans(source)
        source_bytes = source.encode("utf-8")
        for change in changes:
            if change["replacement"] == change["original"]:
                continue  # an identity mutant changes nothing, so it can never be killed; never schedule it
            mutated = _apply(source_bytes, spans, change)
            label = f"{relpath}:{change['change_kind']} {change['original']}->{change['replacement']}@{change['location']}"
            if mutated is None:
                unspliced.append({"operator": change["change_kind"], "label": label})
                continue
            mutants.append({"fqmn": fqmn, "path": str(path), "source": mutated,
                            "operator": change["change_kind"], "label": label})
    return mutants, unspliced


def _adequacy(mutants, survivors, undecided, declared):
    """Aggregate the run into the gate report (spec §9.6). The baseline suite passed, so each mutant's
    observed output is its own run's outcome: a survivor's suite also passed (output identical to the
    baseline), a caught mutant's suite failed (output differs), and an undecided mutant's run did not
    complete. classify_mutant_result turns those observations into the closed verdict — caught,
    set_aside, undecided — the single definition shared with honest-test. A set_aside or undecided
    verdict counts toward adequacy only when it is declared in mutants_setaside.json with a reason;
    otherwise it is an undeclared survivor or undecided that fails the gate. Adequacy holds iff caught
    plus declared set_aside equals the total and nothing is left undeclared."""
    survivor_labels = {s["label"] for s in survivors}
    undecided_by_label = {u["label"]: u for u in undecided}
    caught = 0
    set_aside = 0
    undeclared = []
    undecided_report = []
    for mutant in mutants:
        label = mutant["label"]
        if label in undecided_by_label:
            verdict = classify_mutant_result("suite passed", "", False)["verdict"]
        elif label in survivor_labels:
            verdict = classify_mutant_result("suite passed", "suite passed", True)["verdict"]
        else:
            verdict = classify_mutant_result("suite passed", "suite failed", True)["verdict"]
        if verdict == "caught":
            caught += 1
        elif verdict == "set_aside":
            if label in declared:
                set_aside += 1
            else:
                undeclared.append({"operator": mutant["operator"], "label": label})
        else:
            stalled = undecided_by_label[label]
            undecided_report.append({"operator": mutant["operator"], "label": label,
                                     "reason": stalled.get("reason", ""), "declared": label in declared})
    adequate = not undeclared and all(u["declared"] for u in undecided_report)
    return {"total": len(mutants), "caught": caught, "set_aside": set_aside,
            "undeclared": undeclared, "undecided": undecided_report, "adequate": adequate}


def _run_module(module, only=None):
    """Fan the mutants across killable warm workers. Each worker runs one mutant at a time; a mutant that
    runs past the deadline (one no in-worker signal could stop) has its worker SIGKILLed and replaced,
    and is reported as undecided. A surviving mutant is one whose worker reported the suite still passing.
    `only` (a filename substring) narrows mutation to one source file for fast iteration."""
    mutants, unspliced = _mutants(module, only)
    pending = list(reversed(mutants))  # pop() from the end
    survivors = []
    undecided = []
    done = 0
    last_memory_poll = 0.0
    with ExitStack() as cleanup:
        workers = []
        for _ in range(min(_WORKERS, len(mutants) or 1)):
            worker = _Worker(module)
            cleanup.callback(worker.stop)
            workers.append(worker)
        while done < len(mutants):
            for worker in workers:
                if worker.current is None and pending:
                    worker.dispatch(pending.pop())
            progressed = False
            for worker in workers:
                if worker.ready():
                    mutant, (outcome, reason) = worker.take()
                    if outcome == "survived":
                        survivors.append({"operator": mutant["operator"], "label": mutant["label"]})
                    elif outcome == "undecided":
                        undecided.append({"operator": mutant["operator"], "label": mutant["label"], "reason": reason})
                    done += 1
                    progressed = True
                elif worker.overdue():
                    stalled = worker.current
                    worker.kill_and_respawn()
                    undecided.append({"operator": stalled["operator"], "label": stalled["label"],
                                      "reason": f"killed at the {_DEADLINE_SECONDS}s deadline"})
                    done += 1
                    progressed = True
            # Cap resident memory by replacing the worker and reporting an undecided verdict.
            # Poll at intervals so the cost of ps stays bounded.
            now = time.monotonic()
            if now - last_memory_poll >= _MEMORY_POLL_SECONDS:
                last_memory_poll = now
                busy = [worker for worker in workers if worker.current is not None]
                rss = _rss_bytes([worker.proc.pid for worker in busy])
                for worker in busy:
                    if rss.get(worker.proc.pid, 0) > _WORKER_RSS_CAP_BYTES:
                        stalled = worker.current
                        worker.kill_and_respawn()
                        undecided.append({"operator": stalled["operator"], "label": stalled["label"],
                                          "reason": "killed at the worker memory ceiling"})
                        done += 1
                        progressed = True
            if not progressed:
                time.sleep(0.002)
    report = _adequacy(mutants, survivors, undecided, _set_aside(module))
    report["unspliced"] = unspliced
    return report


def main(modules):
    # Baseline and mutant workers inherit the same mode. Participating suites report the
    # first observed failure; a passing run still exercises every probe.
    os.environ["HONEST_MUTATION"] = "1"
    status = 0
    for module in modules:
        # `module:filename-substring` narrows mutation to matching source files for fast iteration.
        module, _, only = module.partition(":")
        baseline, why = _baseline_verdict(module, only)
        if baseline == "undecided":
            print(f"mutate: honest-{module} — the unmutated source is UNDECIDED ({why}). Every mutant "
                  f"would be judged by the clock rather than by the suite, so no verdict in this run "
                  f"would mean anything. Raise the bound, or make the suite finish inside it.", file=sys.stderr)
            status = 1
            continue
        if baseline != "survived":
            print(f"mutate: honest-{module} — the conformance suite does not pass on the unmutated source; "
                  f"adequacy is undefined until it is green (fix the suite first).", file=sys.stderr)
            status = 1
            continue
        report = _run_module(module, only or None)
        print(f"mutate: honest-{module} — {report['caught']} caught, {report['set_aside']} set aside, "
              f"{len(report['undeclared'])} undeclared, {len(report['undecided'])} undecided of {report['total']} mutants")
        for survivor in report["undeclared"]:
            print(f"  SURVIVED  {survivor['operator']}  {survivor['label']}")
        for stalled in report["undecided"]:
            # Declared and undeclared print differently. Both are undecided, but only one of them
            # blocks, and a reader looking at three identical lines cannot tell which is the fault.
            standing = "declared" if stalled["declared"] else "UNDECLARED — this is what fails the gate"
            print(f"  UNDECIDED {stalled['operator']}  {stalled['label']}\n"
                  f"              {stalled['reason']}; {standing}")
        if report["unspliced"]:
            print(f"mutate: honest-{module} — {len(report['unspliced'])} of "
                  f"{report['total'] + len(report['unspliced'])} mutants could not be spliced into the source. "
                  f"mutate_source generated them but the harness could not place them, so the stamped location "
                  f"and the span lookup disagree — a harness fault, not a suite fault. The gate cannot measure "
                  f"what it cannot splice, so this is a hard failure.", file=sys.stderr)
            for miss in report["unspliced"]:
                print(f"  UNSPLICED {miss['operator']}  {miss['label']}", file=sys.stderr)
            status = 1
        if not report["adequate"]:
            status = 1
    if status == 0:
        print("mutate: every mutant is caught or declared equivalent — the suite is mutation-adequate.")
    else:
        print("mutate: add a conformance case that catches each survivor above, or declare it equivalent "
              "with a reason in conformance/mutants_setaside.json. An UNDECIDED mutant is not a survivor "
              "and not a catch: its run never finished, so nothing judged it. Give it room to finish, or "
              "declare it non-terminating with that reason once someone has looked.", file=sys.stderr)
    return status


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
