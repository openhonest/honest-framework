"""Prepare and run isolated jobs and manage ownership of worker trees."""

import contextlib
import ctypes
import ctypes.util
import errno as error_numbers
import functools
import importlib.abc
import importlib.machinery
import importlib.util
import io
import json
import multiprocessing
import multiprocessing.connection
import os
import pathlib
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import types
try:
    import fcntl
except ImportError:
    fcntl = None
from .schedule_results import addresses_admitted

JOB_TREE_PREFIX = "honest-mutation-job-"
CONTROLLER_PREFIX = "honest-mutation-controller-"
LEASE_SECONDS = 60


class SuiteAlarm(BaseException):
    """The alarm run_suite set. It is not an Exception, so a suite that catches Exception cannot absorb it."""


# inherits: hd=python/honest-mutation/honest-mutation.hd::read_replication_laws -> feature=specs/features/honest-mutation.feature::read_replication_laws reads the listed identifiers -> test=python/honest-mutation/conformance/probe_replication_fixture_protocol.py::probe_replication_fixture_protocol
# hd: read_replication_laws
def read_replication_laws(root, module):
    path = os.path.join(root, f"honest-{module}", "conformance", "replication_laws.json")
    try:
        with open(path, "rb") as handle:
            listed = json.loads(handle.read())
    except FileNotFoundError:
        return []
    except (OSError, ValueError, RecursionError):
        return None
    match listed:
        case list():
            shaped = all(isinstance(law, str) and re.fullmatch(r"[a-z0-9_]{1,128}", law) is not None for law in listed)
            match shaped and len(set(listed)) == len(listed):
                case True:
                    return listed
    return None


# inherits: hd=python/honest-mutation/honest-mutation.hd::serve_jobs -> feature=specs/features/honest-mutation.feature::serve_jobs serves one job and returns -> test=python/honest-mutation/conformance/probe_serve_jobs_loop.py::probe_serve_jobs_loop
# hd: serve_jobs
def serve_jobs(root, module, worker, timeout_seconds, tasks, results, fixture, addresses, held):
    run_worker(root, module, timeout_seconds, tasks, results, fixture, addresses)


# inherits: hd=python/honest-mutation/honest-mutation.hd::run_worker -> feature=specs/features/honest-mutation.feature::run_worker sends cleanup_failed for every fault of the cleanup -> test=python/honest-mutation/conformance/probe_run_worker_cleanup_faults.py::probe_run_worker_cleanup_faults
# inherits: hd=python/honest-mutation/honest-mutation.hd::run_worker -> feature=specs/features/honest-mutation.feature::run_worker drops fixture targets only with a fixture directory -> test=python/honest-mutation/conformance/probe_run_worker_drop_targets.py::probe_run_worker_drop_targets
# inherits: hd=python/honest-mutation/honest-mutation.hd::run_worker -> feature=specs/features/honest-mutation.feature::run_worker serves one job and leaves a second task unread -> test=python/honest-mutation/conformance/probe_run_worker_each_job.py::probe_run_worker_each_job
# inherits: hd=python/honest-mutation/honest-mutation.hd::run_worker -> feature=specs/features/honest-mutation.feature::run_worker reports an exception outside the suite as worker_exception -> test=python/honest-mutation/conformance/probe_run_worker_exception.py::probe_run_worker_exception
# inherits: hd=python/honest-mutation/honest-mutation.hd::run_worker -> feature=specs/features/honest-mutation.feature::run_worker ends without a message when preparation of the worker fails -> test=python/honest-mutation/conformance/probe_run_worker_failed_prepare.py::probe_run_worker_failed_prepare
# inherits: hd=python/honest-mutation/honest-mutation.hd::run_worker -> feature=specs/features/honest-mutation.feature::run_worker sends a worker_exception without attempting cleanup -> test=python/honest-mutation/conformance/probe_run_worker_no_cleanup.py::probe_run_worker_no_cleanup
# inherits: hd=python/honest-mutation/honest-mutation.hd::run_worker -> feature=specs/features/honest-mutation.feature::run_worker reports a job process with no working directory as worker_exception -> test=python/honest-mutation/conformance/probe_run_worker_no_cwd.py::probe_run_worker_no_cwd
# inherits: hd=python/honest-mutation/honest-mutation.hd::run_worker -> feature=specs/features/honest-mutation.feature::run_worker returns without a message when told to stop before a job -> test=python/honest-mutation/conformance/probe_run_worker_stop_before_job.py::probe_run_worker_stop_before_job
# hd: run_worker
def run_worker(root, module, timeout_seconds, tasks, results, fixture, addresses):
    owner = read_owner()
    match controller_copy(__file__):
        case None:
            pass
        case copy:
            claim_directory(copy, f"worker-{owner['pid']}.json", owner)
    match addresses_admitted(read_replication_laws(root, module), addresses, fixture):
        case False:
            return
    suite = prepare_worker(root, module, fixture, addresses)
    job = receive_job(tasks)
    match job:
        case None:
            return
    tree = make_job_tree(suite["tree_base"], suite["runner_path"], job, owner)
    match tree:
        case None:
            run = {"ending": "worker_exception", "errno": None}
        case {"storage_errno": number}:
            run = {"ending": "storage_error", "errno": number}
        case {"top": top}:
            run = run_suite({**suite, "tree": tree}, job, timeout_seconds, bool(addresses))
            remove_job_tree(top)
    match fixture:
        case None:
            law = None
        case {"directory": directory}:
            law = read_law(directory)
    match (run["ending"], fixture):
        case ("worker_exception" | "storage_error", _) | (_, None):
            cleaned = True
        case _:
            cleaned = drop_targets()
    send_message(results, worker_message(run, cleaned, timeout_seconds, law))


# inherits: hd=python/honest-mutation/honest-mutation.hd::prepare_worker -> feature=specs/features/honest-mutation.feature::prepare_worker loads the suite from under the given root -> test=python/honest-mutation/conformance/probe_prepare_worker_given_root.py::probe_prepare_worker_given_root
# inherits: hd=python/honest-mutation/honest-mutation.hd::prepare_worker -> feature=specs/features/honest-mutation.feature::prepare_worker sets mutation mode before any suite code -> test=python/honest-mutation/conformance/probe_prepare_worker_mutation_mode.py::probe_prepare_worker_mutation_mode
# inherits: hd=python/honest-mutation/honest-mutation.hd::prepare_worker -> feature=specs/features/honest-mutation.feature::prepare_worker raises a refused campaign connection or reset -> test=python/mutate_report_run_conformance/probe_prepare_worker_refused_reset.py::probe_prepare_worker_refused_reset
# inherits: hd=python/honest-mutation/honest-mutation.hd::prepare_worker -> feature=specs/features/honest-mutation.feature::prepare_worker gives the persist fixture a campaign target that it resets by schema -> test=python/mutate_report_run_conformance/probe_prepare_worker_schema_reset.py::probe_prepare_worker_schema_reset
# inherits: hd=python/honest-mutation/honest-mutation.hd::prepare_worker -> feature=specs/features/honest-mutation.feature::prepare_worker removes inherited PostgreSQL settings for a fixture -> test=python/mutate_report_run_conformance/probe_prepare_worker_removes_inherited_postgresql_settings.py::probe_prepare_worker_removes_inherited_postgresql_settings
# hd: prepare_worker
def prepare_worker(root, module, fixture, addresses):
    tree_base = tempfile.tempdir or os.environ.get("TMPDIR")
    sys.dont_write_bytecode = True
    os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
    for name in list(os.environ):
        match name.startswith(("TURSO_", "LIBSQL_")) or name in ("HONEST_REPLICATION_PRIMARIES", "HONEST_LAW_FILE", "HONEST_SYNC_SERVER"):
            case True:
                del os.environ[name]
    match bool(addresses):
        case True:
            os.environ["HOME"] = os.environ["XDG_CONFIG_HOME"] = fixture["directory"]
            os.environ["HONEST_REPLICATION_PRIMARIES"] = json.dumps(addresses)
    os.environ["HONEST_MUTATION"] = "1"
    match fixture:
        case None:
            pass
        case {"target": target, "directory": directory}:
            # libpq lets PGHOSTADDR override the socket, so no inherited setting stays.
            for name in list(filter(lambda name: name.startswith("PG"), os.environ)):
                del os.environ[name]
            os.environ["HONEST_MUTATION_POSTGRES_TARGET"] = target
            os.environ["HONEST_LAW_FILE"] = os.path.join(directory, "law")
            os.environ["TMPDIR"] = tempfile.tempdir = directory
    conformance = os.path.join(root, f"honest-{module}", "conformance")
    runner_path = os.path.join(conformance, "run_conformance.py")
    sys.path.insert(0, conformance)
    finder = types.SimpleNamespace(specs={})
    finder.find_spec = lambda name, path, target: finder.specs.get(name)
    sys.meta_path.insert(0, finder)
    sys.argv = [runner_path]
    with open(runner_path, encoding="utf-8") as handle:
        runner_code = compile(handle.read(), runner_path, "exec")
    return {"runner_path": runner_path, "runner_code": runner_code, "package": f"honest_{module}", "finder": finder, "tree_base": tree_base}


# inherits: hd=python/honest-mutation/honest-mutation.hd::receive_job -> feature=specs/features/honest-mutation.feature::receive_job blocks for the one task of its process -> test=python/honest-mutation/conformance/probe_receive_job_blocks.py::probe_receive_job_blocks
# hd: receive_job
def receive_job(tasks):
    return tasks.recv()


# inherits: hd=python/honest-mutation/honest-mutation.hd::expire_suite -> feature=specs/features/honest-mutation.feature::expire_suite raises the worker alarm when SIGALRM arrives -> test=python/honest-mutation/conformance/probe_expire_suite_boundary.py::probe_expire_suite_boundary
# hd: expire_suite
def expire_suite(number, frame):
    match suite_alarm_requested(number):
        case True:
            raise SuiteAlarm


# inherits: hd=python/honest-mutation/honest-mutation.hd::suite_alarm_requested -> feature=specs/features/honest-mutation.feature::suite_alarm_requested classifies the delivered signal -> test=python/honest-mutation/conformance/probe_expire_suite_boundary.py::probe_expire_suite_boundary
# hd: suite_alarm_requested
def suite_alarm_requested(number):
    return matches_suite_signal(number, signal.SIGALRM)


# inherits: hd=python/honest-mutation/honest-mutation.hd::matches_suite_signal -> feature=specs/features/honest-mutation.feature::matches_suite_signal identifies the configured alarm -> test=python/honest-mutation/conformance/probe_expire_suite_boundary.py::probe_expire_suite_boundary
# hd: matches_suite_signal
def matches_suite_signal(number, configured):
    return number == configured


# inherits: hd=python/honest-mutation/honest-mutation.hd::run_suite -> feature=specs/features/honest-mutation.feature::run_suite answers alarm only for its own alarm and restores the process -> test=python/honest-mutation/conformance/probe_run_suite_alarm.py::probe_run_suite_alarm
# inherits: hd=python/honest-mutation/honest-mutation.hd::run_suite -> feature=specs/features/honest-mutation.feature::run_suite names how the suite ended -> test=python/honest-mutation/conformance/probe_run_suite_endings.py::probe_run_suite_endings
# inherits: hd=python/honest-mutation/honest-mutation.hd::run_suite -> feature=specs/features/honest-mutation.feature::run_suite serves the job's source from memory -> test=python/honest-mutation/conformance/probe_run_suite_memory_source.py::probe_run_suite_memory_source
# inherits: hd=python/honest-mutation/honest-mutation.hd::run_suite -> feature=specs/features/honest-mutation.feature::run_suite answers worker_exception without running the runner when the process has no working directory -> test=python/honest-mutation/conformance/probe_run_suite_no_cwd.py::probe_run_suite_no_cwd
# inherits: hd=python/honest-mutation/honest-mutation.hd::run_suite -> feature=specs/features/honest-mutation.feature::run_suite discards loaded target and conformance modules before the runner -> test=python/honest-mutation/conformance/probe_run_suite_reload.py::probe_run_suite_reload
# inherits: hd=python/honest-mutation/honest-mutation.hd::run_suite -> feature=specs/features/honest-mutation.feature::run_suite reports an OSError raised by the suite with its error number -> test=python/honest-mutation/conformance/probe_run_suite_suite_oserror.py::probe_run_suite_suite_oserror
# inherits: hd=python/honest-mutation/honest-mutation.hd::run_suite -> feature=specs/features/honest-mutation.feature::run_suite answers worker_exception for a fault while preparing the job -> test=python/honest-mutation/conformance/probe_run_suite_prepare_fault.py::probe_run_suite_prepare_fault
# inherits: hd=python/honest-mutation/honest-mutation.hd::run_suite -> feature=specs/features/honest-mutation.feature::run_suite answers worker_exception for a fault while restoring after the suite -> test=python/honest-mutation/conformance/probe_run_suite_restore_fault.py::probe_run_suite_restore_fault
# inherits: hd=python/honest-mutation/honest-mutation.hd::run_suite -> feature=specs/features/honest-mutation.feature::run_suite answers worker_exception for a BaseException that no ending names -> test=python/honest-mutation/conformance/probe_run_suite_base_exception.py::probe_run_suite_base_exception
# inherits: hd=python/honest-mutation/honest-mutation.hd::run_suite -> feature=specs/features/honest-mutation.feature::run_suite locates a loaded module without a __file__ by its __path__ -> test=python/honest-mutation/conformance/probe_run_suite_namespace_package.py::probe_run_suite_namespace_package
# inherits: hd=python/honest-mutation/honest-mutation.hd::run_suite -> feature=specs/features/honest-mutation.feature::run_suite distinguishes the Honest Test cleanup marker from ordinary suite errors -> test=python/honest-mutation/conformance/probe_run_suite_cleanup_marker.py::probe_run_suite_cleanup_marker
# hd: run_suite
def run_suite(suite, job, timeout_seconds, fixtured):
    try:
        # The job context comes first, outside the handling of the suite's errors: its faults are worker_exception.
        os.getcwd()
        # A file loader with no file times reads and writes no bytecode cache, so nothing is written to disk.
        loader = importlib.machinery.SourceFileLoader(job["fqmn"], job["path"])
        loader.get_data = {job["path"]: job["source"].encode("utf-8")}.__getitem__
        loader.path_stats = functools.partial(importlib.abc.SourceLoader.path_stats, loader)
        suite["finder"].specs = {job["fqmn"]: importlib.util.spec_from_file_location(job["fqmn"], job["path"], loader=loader)}
        package = suite["package"]
        conformance = os.path.abspath(os.path.dirname(suite["runner_path"]))
        discard = []
        for name, module in list(sys.modules.items()):
            metadata = getattr(module, "__dict__", {})
            filename = metadata.get("__file__")
            match (filename, "__path__" in metadata):
                case (None | "", True):
                    locations = metadata["__path__"]
                case (None | "", False):
                    locations = ()
                case _:
                    locations = (filename,)
            locations = [os.path.abspath(location) for location in locations]
            kept = package == "honest_persist" and name in ("postgres_fixture", "turso_fixture") and locations == [os.path.join(conformance, name + ".py")]
            inside = any(location == conformance or location.startswith(conformance + os.sep) for location in locations)
            match (name == package or name.startswith(package + "."), inside and not kept):
                case (True, _) | (_, True):
                    discard.append(name)
        # Namespace paths can consult their parent in sys.modules while iterating, so removal comes after.
        for name in discard:
            del sys.modules[name]
        # A suite that patches these and fails to restore them could stop this process from reporting its one job.
        patchable = ("asyncio", "getpass", "multiprocessing", "os", "platform", "random", "secrets", "threading", "time", "uuid")
        saved = [(sys.modules[name], dict(sys.modules[name].__dict__)) for name in filter(lambda name: name in sys.modules, patchable)]
        handlers = {number: signal.getsignal(number) for number in (signal.SIGALRM, signal.SIGINT, signal.SIGTERM)}

        ending, errno = "returned", None
        signal.signal(signal.SIGALRM, expire_suite)
        try:
            match suite:
                case {"tree": {"top": top, "runner_path": runner_file}}:
                    conformance_slot = sys.path.index(conformance)
                    os.chdir(top)
                    sys.path[conformance_slot] = os.path.dirname(runner_file)
                case _:
                    runner_file = suite["runner_path"]
            signal.alarm(timeout_seconds)
            try:
                with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                    exec(suite["runner_code"], {"__name__": "__main__", "__file__": runner_file})
            except SystemExit as stop:
                match (stop.code, fixtured, package):
                    case (None | 0, _, _):
                        ending = "exit_zero"
                    case (2, True, _):
                        ending = "fixture_fault"
                    case (86, _, "honest_test"):
                        ending = "worker_exception"
                    case _:
                        ending = "exit_nonzero"
            except SuiteAlarm:
                ending = "alarm"
            except MemoryError:
                ending = "memory_error"
            except TimeoutError:
                ending = "suite_exception"  # the suite's own, although it is an OSError
            except OSError as error:
                ending, errno = "os_error", error.errno
            except Exception:
                ending = "suite_exception"
        finally:
            signal.alarm(0)
            for module, before in saved:
                # The interpreter and this worker can still be using the module. Keep its unchanged bindings live
                # while the suite's edits are undone (923ae63, which fixed the same step in the flat worker).
                namespace = module.__dict__
                for name in namespace.keys() - before.keys():
                    del namespace[name]
                for name, value in before.items():
                    match name in namespace and namespace[name] is value:
                        case False:
                            namespace[name] = value
            for number, handler in filter(lambda row: row[1] is not None, handlers.items()):
                signal.signal(number, handler)
            suite["finder"].specs = {}
        return {"ending": ending, "errno": errno}
    except BaseException:
        return {"ending": "worker_exception", "errno": None}


# inherits: hd=python/honest-mutation/honest-mutation.hd::process_start -> feature=specs/features/honest-mutation.feature::process_start answers the start text, the empty text, or NOTHING -> test=python/honest-mutation/conformance/probe_process_start_answers_the_start_text_the_empty_text_or.py::probe_process_start_answers_the_start_text_the_empty_text_or
# hd: process_start
def process_start(pid):
    try:
        done = subprocess.run(["/bin/ps", "-o", "lstart=", "-p", str(pid)], capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        return None
    match (done.returncode, done.stdout.strip()):
        case (1, ""):
            return ""
        case (0, ""):
            return None
        case (0, text):
            return text
    return None


# inherits: hd=python/honest-mutation/honest-mutation.hd::read_wall_time -> feature=specs/features/honest-mutation.feature::read_wall_time reads the wall clock -> test=python/honest-mutation/conformance/probe_read_wall_time_reads_the_wall_clock.py::probe_read_wall_time_reads_the_wall_clock
# hd: read_wall_time
def read_wall_time():
    return time.time()


# inherits: hd=python/honest-mutation/honest-mutation.hd::read_owner -> feature=specs/features/honest-mutation.feature::read_owner answers this process and its start -> test=python/honest-mutation/conformance/probe_read_owner_answers_this_process_and_its_start.py::probe_read_owner_answers_this_process_and_its_start
# hd: read_owner
def read_owner():
    return {"pid": os.getpid(), "start": process_start(os.getpid())}


# inherits: hd=python/honest-mutation/honest-mutation.hd::hold_lock -> feature=specs/features/honest-mutation.feature::hold_lock answers NOTHING when the lock cannot be taken -> test=python/honest-mutation/conformance/probe_hold_lock_answers_nothing_when_the_lock_cannot_be_take.py::probe_hold_lock_answers_nothing_when_the_lock_cannot_be_take
# inherits: hd=python/honest-mutation/honest-mutation.hd::hold_lock -> feature=specs/features/honest-mutation.feature::hold_lock takes a shared lock and answers the open file -> test=python/honest-mutation/conformance/probe_hold_lock_takes_a_shared_lock_and_answers_the_open_fil.py::probe_hold_lock_takes_a_shared_lock_and_answers_the_open_fil
# hd: hold_lock
def hold_lock(directory):
    match fcntl:
        case None:
            return None
    try:
        descriptor = os.open(os.path.join(directory, "held.lock"), os.O_RDWR | os.O_CREAT, 0o600)
    except OSError:
        return None
    try:
        fcntl.flock(descriptor, fcntl.LOCK_SH | fcntl.LOCK_NB)
        return multiprocessing.connection.Connection(descriptor, readable=False, writable=True)
    except Exception:
        os.close(descriptor)
        return None


# inherits: hd=python/honest-mutation/honest-mutation.hd::claim_directory -> feature=specs/features/honest-mutation.feature::claim_directory writes the owner record as JSON -> test=python/honest-mutation/conformance/probe_claim_directory_writes_the_owner_record_as_json.py::probe_claim_directory_writes_the_owner_record_as_json
# hd: claim_directory
def claim_directory(directory, name, owner):
    pathlib.Path(directory, name).write_text(json.dumps(owner), encoding="utf-8")


# inherits: hd=python/honest-mutation/honest-mutation.hd::controller_copy -> feature=specs/features/honest-mutation.feature::controller_copy names the launcher copy that holds a file -> test=python/honest-mutation/conformance/probe_controller_copy_names_the_launcher_copy_that_holds_a_f.py::probe_controller_copy_names_the_launcher_copy_that_holds_a_f
# hd: controller_copy
def controller_copy(file):
    parts = pathlib.Path(file).resolve().parents
    match len(parts) > 3 and parts[2].name.startswith(CONTROLLER_PREFIX):
        case True:
            return str(parts[2])
    return None


# inherits: hd=python/honest-mutation/honest-mutation.hd::make_job_tree -> feature=specs/features/honest-mutation.feature::make_job_tree leaves out a root entry the user cannot read -> test=python/honest-mutation/conformance/probe_make_job_tree_leaves_out_a_root_entry_the_user_cannot_re.py::probe_make_job_tree_leaves_out_a_root_entry_the_user_cannot_re
# inherits: hd=python/honest-mutation/honest-mutation.hd::make_job_tree -> feature=specs/features/honest-mutation.feature::make_job_tree makes a plain copy where no clone is offered -> test=python/honest-mutation/conformance/probe_make_job_tree_makes_a_plain_copy_where_no_clone_is_off.py::probe_make_job_tree_makes_a_plain_copy_where_no_clone_is_off
# inherits: hd=python/honest-mutation/honest-mutation.hd::make_job_tree -> feature=specs/features/honest-mutation.feature::make_job_tree mirrors the workspace and writes the job source only inside the copy -> test=python/honest-mutation/conformance/probe_make_job_tree_mirrors_the_workspace_and_writes_the_job.py::probe_make_job_tree_mirrors_the_workspace_and_writes_the_job
# inherits: hd=python/honest-mutation/honest-mutation.hd::make_job_tree -> feature=specs/features/honest-mutation.feature::make_job_tree removes its directory and answers NOTHING when the copy fails -> test=python/honest-mutation/conformance/probe_make_job_tree_removes_its_directory_and_answers_nothing_w.py::probe_make_job_tree_removes_its_directory_and_answers_nothing_w
# inherits: hd=python/honest-mutation/honest-mutation.hd::make_job_tree -> feature=specs/features/honest-mutation.feature::make_job_tree replaces a directory of its name left by an earlier process -> test=python/honest-mutation/conformance/probe_make_job_tree_replaces_a_directory_of_its_name_left_by_an_ea.py::probe_make_job_tree_replaces_a_directory_of_its_name_left_by_an_ea
# hd: make_job_tree
def make_job_tree(base, runner_path, job, owner):
    conformance = pathlib.Path(runner_path).resolve().parent
    module_dir = conformance.parent
    root = module_dir.parent
    top = pathlib.Path(base or tempfile.gettempdir()) / f"{JOB_TREE_PREFIX}{os.getpid()}"
    shutil.rmtree(top, ignore_errors=True)
    # Where the platform offers a copy-on-write clone of a directory, one call makes each entry and no byte is copied until a suite writes it.
    match sys.platform:
        case "darwin":
            clone = getattr(ctypes.CDLL(ctypes.util.find_library("c"), use_errno=True), "clonefile", None)
        case _:
            clone = None
    match clone:
        case None:
            pass
        case _:
            clone.argtypes = [ctypes.c_char_p, ctypes.c_char_p, ctypes.c_uint32]
    try:
        top.mkdir()
        (top / "owner.json").write_text(json.dumps(owner), encoding="utf-8")
        for entry in root.iterdir():
            match entry.name.startswith("."):
                case True:
                    continue
            cloned = False
            match clone:
                case None:
                    pass
                case _:
                    cloned = clone(os.fsencode(entry), os.fsencode(top / entry.name), 0) == 0
            match cloned:
                case True:
                    continue
            try:
                match entry.is_dir():
                    case True:
                        shutil.copytree(entry, top / entry.name, symlinks=True, ignore=shutil.ignore_patterns("__pycache__"))
                    case False:
                        shutil.copy2(entry, top / entry.name)
            except PermissionError as error:
                match error.filename:
                    case str() as path:
                        match pathlib.Path(path).is_relative_to(entry):
                            case True:
                                continue  # unreadable in the original workspace
                raise
        target = top / pathlib.Path(job["path"]).resolve().relative_to(root)
        target.write_text(job["source"], encoding="utf-8")
    except OSError as error:
        shutil.rmtree(top, ignore_errors=True)
        match error.errno:
            case error_numbers.ENOSPC | error_numbers.EDQUOT:
                return {"storage_errno": error.errno}
        return None
    except BaseException:
        shutil.rmtree(top, ignore_errors=True)
        return None
    return {"top": str(top), "runner_path": str(top / module_dir.name / "conformance" / pathlib.Path(runner_path).name)}


# inherits: hd=python/honest-mutation/honest-mutation.hd::remove_job_tree -> feature=specs/features/honest-mutation.feature::remove_job_tree removes the directory and not what its links point at -> test=python/honest-mutation/conformance/probe_remove_job_tree_removes_the_directory_and_not_what_its.py::probe_remove_job_tree_removes_the_directory_and_not_what_its
# hd: remove_job_tree
def remove_job_tree(top):
    shutil.rmtree(top, ignore_errors=True)


# inherits: hd=python/honest-mutation/honest-mutation.hd::read_claims -> feature=specs/features/honest-mutation.feature::read_claims lists only readable entries of the two kinds -> test=python/honest-mutation/conformance/probe_read_claims_lists_only_readable_entries_of_the_two_kin.py::probe_read_claims_lists_only_readable_entries_of_the_two_kin
# hd: read_claims
def read_claims(base):
    claims = []
    for entry in sorted(pathlib.Path(base).iterdir()):
        match entry.name.split("-"):
            case ["honest", "mutation", "job", *_]:
                kind = "job"
            case ["honest", "mutation", "controller", *_]:
                kind = "controller"
            case _:
                kind = None
        match (kind, entry.is_symlink()):
            case (None, _) | (_, True):
                continue
        try:
            mine = entry.is_dir() and entry.stat().st_uid == os.getuid()
            owner = json.loads(entry.joinpath("owner.json").read_text(encoding="utf-8"))
            workers = [json.loads(path.read_text(encoding="utf-8")) for path in sorted(entry.glob("worker-*.json"))]
            leases = [json.loads(path.read_text(encoding="utf-8"))["expires"] for path in sorted(entry.glob("lease-*.json"))]
        except (OSError, ValueError):
            continue
        held = False
        match fcntl:
            case None:
                pass
            case _:
                try:
                    descriptor = os.open(entry / "held.lock", os.O_RDONLY)
                except OSError:
                    pass
                else:
                    try:
                        fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    except OSError:
                        held = True
                    finally:
                        os.close(descriptor)
        claims.append({"path": str(entry), "kind": kind, "mine": mine, "owner": owner, "workers": workers, "leases": leases, "held": held})
    return claims


# inherits: hd=python/honest-mutation/honest-mutation.hd::claim_process_live -> feature=specs/features/honest-mutation.feature::claim_process_live distinguishes the same process from a reused process number -> test=python/honest-mutation/conformance/probe_decide_stale_removes_only_an_entry_whose_owner_and_wor.py::probe_decide_stale_removes_only_an_entry_whose_owner_and_wor
# hd: claim_process_live
def claim_process_live(who, starts):
    listed = starts.get(str(who["pid"]))
    return listed is None or (listed != "" and who["start"] in (None, listed))


# inherits: hd=python/honest-mutation/honest-mutation.hd::decide_stale -> feature=specs/features/honest-mutation.feature::decide_stale removes only an entry whose owner and workers are all gone -> test=python/honest-mutation/conformance/probe_decide_stale_removes_only_an_entry_whose_owner_and_wor.py::probe_decide_stale_removes_only_an_entry_whose_owner_and_wor
# hd: decide_stale
def decide_stale(claims, starts, now):
    doomed = []
    for claim in claims:
        match (claim["mine"], claim_process_live(claim["owner"], starts), any(claim_process_live(worker, starts) for worker in claim["workers"]), any(expires > now for expires in claim["leases"]), claim["held"]):
            case (True, False, False, False, False):
                doomed.append(claim["path"])
    return doomed


# inherits: hd=python/honest-mutation/honest-mutation.hd::sweep_stale -> feature=specs/features/honest-mutation.feature::sweep_stale removes dead directories and keeps live ones -> test=python/honest-mutation/conformance/probe_sweep_stale_removes_dead_directories_and_keeps_live_on.py::probe_sweep_stale_removes_dead_directories_and_keeps_live_on
# hd: sweep_stale
def sweep_stale(base):
    claims = read_claims(base)
    starts = {}
    for claim in claims:
        for who in [claim["owner"], *claim["workers"]]:
            starts[str(who["pid"])] = process_start(who["pid"])
    doomed = decide_stale(claims, starts, read_wall_time())
    for path in doomed:
        remove_job_tree(path)
    return len(doomed)


# inherits: hd=python/honest-mutation/honest-mutation.hd::read_law -> feature=specs/features/honest-mutation.feature::read_law accepts only one identifier -> test=python/honest-mutation/conformance/probe_read_law_accepts_only_one_identifier.py::probe_read_law_accepts_only_one_identifier
# hd: read_law
def read_law(directory):
    try:
        with open(os.path.join(directory, "law"), "rb") as handle:
            data = handle.read(129)
    except OSError:
        # An absent or unreadable record names no law.
        return None
    match re.fullmatch(rb"[a-z0-9_]{1,128}", data):
        case None:
            return None
        case _:
            return data.decode("ascii")


# inherits: hd=python/honest-mutation/honest-mutation.hd::drop_targets -> feature=specs/features/honest-mutation.feature::drop_targets has no database to drop in a campaign -> test=python/mutate_report_run_conformance/probe_drop_targets_campaign.py::probe_drop_targets_campaign
# inherits: hd=python/honest-mutation/honest-mutation.hd::drop_targets -> feature=specs/features/honest-mutation.feature::drop_targets answers whether cleanup succeeded and keeps no error text -> test=python/honest-mutation/conformance/probe_drop_targets_states.py::probe_drop_targets_states
# hd: drop_targets
def drop_targets():
    try:
        cleanup = getattr(sys.modules.get("postgres_fixture"), "_drop_targets", None)
        match cleanup:
            case None:
                return True
        cleanup()
    except BaseException:
        # The error can quote the connection target, so it is neither read nor kept.
        return False
    return True


# inherits: hd=python/honest-mutation/honest-mutation.hd::worker_message -> feature=specs/features/honest-mutation.feature::worker_message lets a cleanup error replace what the run observed -> test=python/honest-mutation/conformance/probe_worker_message_cleanup.py::probe_worker_message_cleanup
# inherits: hd=python/honest-mutation/honest-mutation.hd::worker_message -> feature=specs/features/honest-mutation.feature::worker_message copies the ending and gives a reason only for an undecided run -> test=python/honest-mutation/conformance/probe_worker_message_endings.py::probe_worker_message_endings
# inherits: hd=python/honest-mutation/honest-mutation.hd::worker_message -> feature=specs/features/honest-mutation.feature::worker_message keeps the law only for an ending that can be caught -> test=python/honest-mutation/conformance/probe_worker_message_keeps_the_law_only_for_a_catchable_ending.py::probe_worker_message_keeps_the_law_only_for_a_catchable_ending
# hd: worker_message
def worker_message(run, cleaned, timeout_seconds, law):
    match cleaned:
        case False:
            return {"ending": "cleanup_failed", "errno": None, "reason": "PostgreSQL fixture cleanup failed", "law": None}
    match run["ending"]:
        case "alarm":
            reason = f"did not finish within {timeout_seconds}s"
        case "memory_error":
            reason = "the suite ran out of memory"
        case "storage_error":
            reason = f"job-tree preparation stopped on storage error {run['errno']}"
        case "os_error":
            reason = f"the suite stopped on operating system error {run['errno']}"
        case "worker_exception":
            reason = "the worker raised outside the suite"
        case "fixture_fault":
            reason = "the replication fixture failed in the job"
        case _:
            reason = None
    match run["ending"]:
        case "exit_nonzero" | "suite_exception" | "os_error":
            named = law
        case _:
            named = None
    return {"ending": run["ending"], "errno": run["errno"], "reason": reason, "law": named}


# inherits: hd=python/honest-mutation/honest-mutation.hd::send_message -> feature=specs/features/honest-mutation.feature::send_message sends the message dict -> test=python/honest-mutation/conformance/probe_send_message_dict.py::probe_send_message_dict
# hd: send_message
def send_message(results, message):
    results.send(message)
