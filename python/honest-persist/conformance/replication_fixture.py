"""The local replication fixture of honest-persist section 11.1, declared in replication-fixture.hd.

Listener startup is unavailable in this build. start_server, observe_server, stop_server and round_trip answer
failure, so preflight fails and no law runs. Standard library only at module level.
"""

import contextlib
import json
import os
import re
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time

_IDENTIFIER = r"[a-z0-9_]{1,128}"
_ADDRESS = r"http://127\.0\.0\.1:([0-9]{1,5})"
_UNAVAILABLE = "listener startup is unavailable in this build: assumptions A1 to A5 are unverified"
_ADVICE = {
    "no_driver": "install the replication driver",
    "no_server_program": "set HONEST_SYNC_SERVER to the absolute path of the sync server program",
    "server_program_refused": "HONEST_SYNC_SERVER must name an executable sync server program",
    "listeners_unreadable": _UNAVAILABLE,
    "server_not_ready": "the server did not become ready",
    "endpoint_not_owned": "free the loopback ports and retry",
    "round_trip_failed": _UNAVAILABLE,
    "endpoint_lost": "the server endpoint was lost",
    "removal_failed": "remove the data directory",
    "law_list_unreadable": "repair replication_laws.json",
    "data_not_made": "free space in the temporary directory",
    "server_not_started": _UNAVAILABLE,
    "stop_failed": "stop the server process",
    "intake_refused": "a job needs one loopback address for each replicating law and a law file",
    "announce_failed": "the current law could not be recorded",
    "law_list_mismatch": "replication_laws.json does not fit the suite",
    "interrupted": "the run was interrupted",
    "listener_unverified": _UNAVAILABLE,
}


def _fault(code):
    match code in _ADVICE:
        case False:
            raise ValueError(f"unknown fault code {code!r}; expected one of {sorted(_ADVICE)}")
    return {"code": code, "advice": _ADVICE[code]}


# hd: preflight
def preflight(server_program, search_path):
    return serve_preflight(server_program, search_path)


# hd: open_primary
def open_primary(law, directory, server_program, search_path):
    return serve_open(law, directory, server_program, search_path)


# hd: close_primary
def close_primary(primary):
    return serve_close(primary)


# hd: run_laws
def run_laws(probes, suite_dir, search_path):
    match os.environ.get("HONEST_MUTATION"):
        case "1":
            return 2
    return run_fixtured(probes, suite_dir, os.environ.get("HONEST_SYNC_SERVER"), search_path)


# hd: run_job_laws
def run_job_laws(probes, suite_dir):
    addresses = os.environ.pop("HONEST_REPLICATION_PRIMARIES", None)
    law_file = os.environ.pop("HONEST_LAW_FILE", None)
    given = None
    try:
        decoded = json.loads(addresses or "null")
    except (ValueError, RecursionError):
        # Text that does not decode is no address map. admit_intake refuses it.
        decoded = None
    match decoded:
        case dict():
            given = decoded
    return run_job(probes, suite_dir, given, law_file)


# hd: serve_preflight
def serve_preflight(server_program, search_path):
    match server_program:
        case None:
            # Nothing is configured, so nothing is made or run.
            return verify_server(None, {})
    scratch = make_scratch()
    match scratch:
        case {"code": _}:
            return scratch
    opening = {"step": None, "server": None, "directory": None}
    try:
        environment = clean_environment(search_path, scratch)
        program = verify_server(server_program, environment)
        match program:
            case {"code": _}:
                return program
        driver = find_driver(environment)
        match driver:
            case None:
                pass
            case _:
                return driver
        opening = begin_open(os.path.join(scratch, "primary-preflight"))
        while opening["step"] is not None:
            state, succeeded, now = None, True, None
            match opening["step"]:
                case "make_data":
                    succeeded = make_data(opening["directory"])
                case "draw_port":
                    opening = {**opening, "port": draw_port()}
                case "start_server":
                    server = start_server(program, opening["port"], opening["directory"], environment)
                    match server:
                        case {"code": _}:
                            succeeded = False
                        case _:
                            opening, now = {**opening, "server": server}, read_clock()
                case "observe":
                    observed = observe_server(opening["server"], opening["port"])
                    state, now = judge_endpoint(observed), observed["now"]
                case "stop_server":
                    succeeded = stop_server(opening["server"])
                case "remove_data":
                    succeeded = remove_data(opening["directory"])
            opening = advance_open(opening, state, succeeded, now)
        match opening["fault"]:
            case None:
                trip = round_trip(f"http://127.0.0.1:{opening['port']}", scratch, environment)
            case open_fault:
                return judge_preflight(open_fault, None, True, True)
        stopped = stop_server(opening["server"])
        removed = remove_data(opening["directory"])
        opening = {**opening, "server": None}
        return judge_preflight(None, trip, stopped, removed)
    finally:
        match opening["server"]:
            case None:
                pass
            case server:
                stop_server(server)
        remove_data(scratch)


# hd: serve_open
def serve_open(law, directory, server_program, search_path):
    # The declaration gives this card no scratch directory, so the job directory is the children's home.
    environment = clean_environment(search_path, os.path.dirname(directory))
    program = verify_server(server_program, environment)
    match program:
        case {"code": _}:
            return program
    opening = begin_open(directory)
    answered = False
    try:
        while opening["step"] is not None:
            state, succeeded, now = None, True, None
            match opening["step"]:
                case "make_data":
                    succeeded = make_data(opening["directory"])
                case "draw_port":
                    opening = {**opening, "port": draw_port()}
                case "start_server":
                    server = start_server(program, opening["port"], opening["directory"], environment)
                    match server:
                        case {"code": _}:
                            succeeded = False
                        case _:
                            opening, now = {**opening, "server": server}, read_clock()
                case "observe":
                    observed = observe_server(opening["server"], opening["port"])
                    state, now = judge_endpoint(observed), observed["now"]
                case "stop_server":
                    succeeded = stop_server(opening["server"])
                case "remove_data":
                    succeeded = remove_data(opening["directory"])
            opening = advance_open(opening, state, succeeded, now)
        primary = primary_of(law, opening)
        answered = True
        return primary
    finally:
        match (answered, opening["server"]):
            case (True, _) | (False, None):
                pass
            case (False, server):
                stop_server(server)
                remove_data(directory)


# hd: serve_close
def serve_close(primary):
    state = judge_endpoint(observe_server(primary["server"], primary["port"]))
    stopped = stop_server(primary["server"])
    removed = remove_data(primary["directory"])
    return judge_close(state, stopped, removed) is None


# hd: run_fixtured
def run_fixtured(probes, suite_dir, server_program, search_path):
    laws = build_laws(probes, read_law_names(suite_dir))
    match laws:
        case {"code": _}:
            print_results([], [laws])
            return suite_status([], [laws])
    results, faults = [], []
    trap = trap_signals()
    scratch, opening = None, {"server": None}
    try:
        made = make_scratch()
        match made:
            case {"code": _}:
                faults.append(made)
            case _:
                scratch = made
                scrub_environment(scratch)
                environment = clean_environment(search_path, scratch)
                program = verify_server(server_program, environment)
                match program:
                    case {"code": _}:
                        faults.append(program)
                    case _:
                        match find_driver(environment):
                            case None:
                                pass
                            case driver:
                                faults.append(driver)
        # Position -1 is the preflight. It must complete without a fault before any law is announced.
        items = list(enumerate([None, *laws], start=-1))
        match faults:
            case []:
                pass
            case _:
                items = []
        for position, law in items:
            match read_interrupt(trap):
                case True:
                    break
            replicates = law is None or law["replicates"]
            primary, address = None, None
            match replicates:
                case True:
                    opening = begin_open(os.path.join(scratch, f"primary-{position + 1}"))
                    while opening["step"] is not None:
                        state, succeeded, now = None, True, None
                        match opening["step"]:
                            case "make_data":
                                succeeded = make_data(opening["directory"])
                            case "draw_port":
                                opening = {**opening, "port": draw_port()}
                            case "start_server":
                                server = start_server(program, opening["port"], opening["directory"], environment)
                                match server:
                                    case {"code": _}:
                                        succeeded = False
                                    case _:
                                        opening, now = {**opening, "server": server}, read_clock()
                            case "observe":
                                observed = observe_server(opening["server"], opening["port"])
                                state, now = judge_endpoint(observed), observed["now"]
                            case "stop_server":
                                succeeded = stop_server(opening["server"])
                            case "remove_data":
                                succeeded = remove_data(opening["directory"])
                        opening = advance_open(opening, state, succeeded, now)
                    primary = primary_of(law and law["name"], opening)
                    match primary:
                        case {"code": _}:
                            faults.append(primary)
                            match law:
                                case None:
                                    break
                            continue
                    address = primary["address"]
            result, trip = None, None
            match law:
                case None:
                    trip = round_trip(address, scratch, environment)
                case _:
                    match (read_interrupt(trap), announce_law(None, law["name"])):
                        case (False, True):
                            # The interrupt raised by trap_signals ends a running law and nothing else.
                            with contextlib.suppress(KeyboardInterrupt):
                                result = run_law(law, address)
                        case (False, False):
                            faults.append(_fault("announce_failed"))
            match primary:
                case None:
                    closing = None
                case _:
                    state = judge_endpoint(observe_server(primary["server"], primary["port"]))
                    stopped = stop_server(primary["server"])
                    removed = remove_data(primary["directory"])
                    opening = {"server": None}
                    match law:
                        case None:
                            closing = judge_preflight(None, trip, stopped, removed)
                        case _:
                            closing = judge_close(state, stopped, removed)
            match (closing, result):
                case (None, None):
                    pass
                case (None, _):
                    results.append(result)
                case _:
                    faults.append(closing)
                    match law:
                        case None:
                            break
        match read_interrupt(trap):
            case True:
                faults.append(_fault("interrupted"))
    finally:
        match opening["server"]:
            case None:
                pass
            case server:
                stop_server(server)
                remove_data(opening["directory"])
        match scratch:
            case None:
                pass
            case _:
                remove_data(scratch)
        restore_signals(trap)
    print_results(results, faults)
    return suite_status(results, faults)


# hd: run_job
def run_job(probes, suite_dir, addresses, law_file):
    laws = build_laws(probes, read_law_names(suite_dir))
    match laws:
        case {"code": _}:
            print_results([], [laws])
            return suite_status([], [laws])
    intake = admit_intake(laws, addresses, law_file)
    match intake:
        case {"code": _}:
            print_results([], [intake])
            return suite_status([], [intake])
    results, faults = [], []
    for law in laws:
        match announce_law(intake["law_file"], law["name"]):
            case False:
                faults.append(_fault("announce_failed"))
                break
        results.append(run_law(law, intake["addresses"].get(law["name"])))
        match results[-1]["failures"]:
            case []:
                pass
            case _:
                break
    print_results(results, faults)
    return suite_status(results, faults)


# hd: verify_server
def verify_server(server_program, environment):
    match server_program:
        case None:
            return _fault("no_server_program")
    match os.path.isabs(server_program) and os.path.isfile(server_program) and os.access(server_program, os.X_OK):
        case False:
            return _fault("server_program_refused")
    match listener_capability():
        case "unverified":
            return _fault("listener_unverified")
    try:
        done = subprocess.run([server_program, "--help"], env=environment, capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.SubprocessError, UnicodeError):
        return _fault("server_program_refused")
    match (done.returncode, "--sync-server" in done.stdout + done.stderr):
        case (0, True):
            return server_program
    return _fault("server_program_refused")


# hd: find_driver
def find_driver(environment):
    try:
        done = subprocess.run([sys.executable, "-c", "import turso.aio.sync"], env=environment, cwd=environment["TMPDIR"], capture_output=True, timeout=30)
    except (OSError, subprocess.SubprocessError):
        return _fault("no_driver")
    match done.returncode:
        case 0:
            return None
    return _fault("no_driver")


# hd: draw_port
def draw_port():
    with socket.socket() as reservation:
        reservation.bind(("127.0.0.1", 0))
        return reservation.getsockname()[1]


# PENDING: listener assumptions A1 to A5 are unverified, so these four cards start and read nothing and answer failure.
# hd: observe_server
def observe_server(server, port):
    return {"running": False, "listeners": None, "pid": 0, "now": time.monotonic()}


# hd: start_server
def start_server(program, port, directory, environment):
    return _fault("server_not_started")


# hd: stop_server
def stop_server(server):
    return False


# hd: round_trip
def round_trip(address, directory, environment):
    return _fault("round_trip_failed")


# hd: read_law_names
def read_law_names(suite_dir):
    try:
        with open(os.path.join(suite_dir, "replication_laws.json"), "rb") as handle:
            names = json.loads(handle.read())
    except FileNotFoundError:
        return []
    except (OSError, ValueError, RecursionError):
        return _fault("law_list_unreadable")
    match names:
        case list():
            shaped = all(isinstance(name, str) and re.fullmatch(_IDENTIFIER, name) is not None for name in names)
            match shaped and len(set(names)) == len(names):
                case True:
                    return names
    return _fault("law_list_unreadable")


# hd: trap_signals
def trap_signals():
    seen = []

    def record(number, frame):
        seen.append(number)
        # Raise only while a law is running, so that no start or stop is cut short.
        while frame is not None:
            match frame.f_code is run_law.__code__:
                case True:
                    raise KeyboardInterrupt
            frame = frame.f_back

    return {"seen": seen, "previous": {number: signal.signal(number, record) for number in (signal.SIGINT, signal.SIGTERM)}}


# hd: read_interrupt
def read_interrupt(trap):
    return bool(trap["seen"])


# hd: restore_signals
def restore_signals(trap):
    for number, previous in trap["previous"].items():
        signal.signal(number, previous)


# hd: read_clock
def read_clock():
    return time.monotonic()


# hd: make_scratch
def make_scratch():
    try:
        return tempfile.mkdtemp(prefix="honest-replication-")
    except OSError:
        return _fault("data_not_made")


# hd: make_data
def make_data(directory):
    try:
        os.mkdir(directory, 0o700)
    except OSError:
        return False
    return True


# hd: remove_data
def remove_data(directory):
    shutil.rmtree(directory, ignore_errors=True)
    return not os.path.lexists(directory)


# hd: scrub_environment
def scrub_environment(home):
    for name in list(os.environ):
        match name.startswith(("TURSO_", "LIBSQL_")):
            case True:
                del os.environ[name]
    os.environ["HOME"] = os.environ["XDG_CONFIG_HOME"] = home


# hd: announce_law
def announce_law(path, name):
    match path:
        case None:
            return True
    try:
        with open(path, "w", encoding="ascii") as handle:
            written = handle.write(name)
    except OSError:
        return False
    return written == len(name)


# hd: run_law
def run_law(law, address):
    try:
        match law["replicates"]:
            case True:
                failures = law["run"](address)
            case False:
                failures = law["run"]()
    except Exception as error:
        failures = [f"raised {type(error).__name__}"]
    return {"name": law["name"], "failures": list(failures)}


# hd: print_results
def print_results(results, faults):
    for fault in faults:
        print(f"FIXTURE FAULT: {fault['code']}: {fault['advice']}")
    for result in results:
        for failure in result["failures"]:
            print(f"LAW FAIL: {result['name']}: {failure}")
    failures = sum(len(result["failures"]) for result in results)
    print(f"laws: {failures} failures across {len(results)} laws run; {len(faults)} fixture faults")


# hd: listener_capability
def listener_capability():
    return "unverified"


# hd: build_laws
def build_laws(probes, listed):
    match listed:
        case {"code": _}:
            return listed
    names = [probe["name"] for probe in probes]
    fits = (
        bool(names)
        and len(set(names)) == len(names)
        and all(re.fullmatch(_IDENTIFIER, name) is not None for name in names)
        and set(listed) <= set(names)
    )
    match fits:
        case False:
            return _fault("law_list_mismatch")
    return [{"name": probe["name"], "replicates": probe["name"] in listed, "run": probe["run"]} for probe in probes]


# hd: begin_open
def begin_open(directory):
    return {"step": "make_data", "directory": directory, "port": None, "server": None, "attempts": 0, "deadline": None, "fault": None}


# hd: advance_open
def advance_open(opening, state, succeeded, now):
    match (opening["step"], state, succeeded):
        case ("make_data", _, True):
            return {**opening, "step": "draw_port"}
        case ("make_data", _, False):
            return {**opening, "step": None, "fault": _fault("data_not_made")}
        case ("draw_port", _, _):
            return {**opening, "step": "start_server", "attempts": opening["attempts"] + 1}
        case ("start_server", _, True):
            return {**opening, "step": "observe", "deadline": now + 10}
        case ("start_server", _, False):
            return {**opening, "step": "remove_data", "fault": _fault("server_not_started")}
        case ("observe", "owned", _):
            return {**opening, "step": None}
        case ("observe", "waiting", _):
            match now < opening["deadline"]:
                case True:
                    return opening
            return {**opening, "step": "stop_server", "fault": _fault("server_not_ready")}
        case ("observe", "lost", _):
            return {**opening, "step": "stop_server"}
        case ("observe", "unreadable", _):
            return {**opening, "step": "stop_server", "fault": _fault("listeners_unreadable")}
        case ("stop_server", _, _):
            stopped = {**opening, "server": None}
            match (opening["fault"], opening["attempts"] < 5):
                case (None, True):
                    return {**stopped, "step": "draw_port"}
                case (None, False):
                    return {**stopped, "step": "remove_data", "fault": _fault("endpoint_not_owned")}
            return {**stopped, "step": "remove_data"}
        case ("remove_data", _, _):
            return {**opening, "step": None}
    raise ValueError("no such step")


# hd: judge_endpoint
def judge_endpoint(observed):
    match observed["listeners"]:
        case None:
            return "unreadable"
    match (observed["running"], observed["listeners"]):
        case (True, []):
            return "waiting"
        case (True, listeners):
            match listeners == [observed["pid"]]:
                case True:
                    return "owned"
    return "lost"


# hd: primary_of
def primary_of(law, opening):
    match opening["fault"]:
        case None:
            return {"law": law, "directory": opening["directory"], "port": opening["port"],
                    "address": f"http://127.0.0.1:{opening['port']}", "server": opening["server"]}
        case fault:
            return fault


# hd: judge_preflight
def judge_preflight(open_fault, trip_fault, stopped, removed):
    match (open_fault, trip_fault, stopped, removed):
        case (None, None, True, True):
            return None
        case (None, None, False, _):
            return _fault("stop_failed")
        case (None, None, True, False):
            return _fault("removal_failed")
        case (None, fault, _, _):
            return fault
    return open_fault


# hd: clean_environment
def clean_environment(search_path, home):
    private = {"HOME": home, "XDG_CONFIG_HOME": home, "TMPDIR": home, "LANG": "C"}
    match search_path:
        case None:
            return private
    return {**private, "PATH": search_path}


# hd: admit_intake
def admit_intake(laws, addresses, law_file):
    refused = _fault("intake_refused")
    names = [law["name"] for law in laws]
    match (law_file, addresses):
        case (None, _) | (_, None):
            return refused
    match len(set(names)) == len(names) and all(re.fullmatch(_IDENTIFIER, name) is not None for name in names):
        case False:
            return refused
    replicating = set(map(lambda law: law["name"], filter(lambda law: law["replicates"], laws)))
    match addresses.keys() == replicating:
        case False:
            return refused
    found = [re.fullmatch(_ADDRESS, str(value)) for value in addresses.values()]
    match all(match is not None and 1 <= int(match[1]) <= 65535 for match in found) and len(set(map(str, addresses.values()))) == len(addresses):
        case False:
            return refused
    return {"addresses": addresses, "law_file": law_file}


# hd: judge_close
def judge_close(state, stopped, removed):
    match (state, stopped, removed):
        case ("unreadable", _, _):
            return _fault("listeners_unreadable")
        case ("lost" | "waiting", _, _):
            return _fault("endpoint_lost")
        case (_, False, _):
            return _fault("stop_failed")
        case (_, _, False):
            return _fault("removal_failed")
    return None


# hd: suite_status
def suite_status(results, faults):
    match (bool(faults), any(result["failures"] for result in results)):
        case (True, _):
            return 2
        case (False, True):
            return 1
    return 0
