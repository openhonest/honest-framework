"""The world-facing layer: the readers that pull source, config, templates and live
modules; the two doors (the CLI run and the pytest collection hook); the orchestrators
that drive the pure core; and the four sinks (spec sections 3.6, 4.8, 8.5, 9.5, 11).
I/O lives only here, at the declared readers, doors and sinks; the orchestrators compose
the pure core and touch the world only through them.
"""

import builtins
import copy
import importlib
import inspect
import io
import json
import math
import os
import selectors
import signal
import subprocess
import sys
import time
import tomllib
from collections.abc import Mapping
from itertools import combinations
from pathlib import Path

from honest_auth import NOTHING, registered_provider, validate_provider
from honest_parse import parse_root_node, walk
from honest_type import fault as type_fault, is_fault
from honest_type.chains import chain_meta, is_chain, is_link, link_meta
from honest_type.state_machine import transition

from honest_test._gate_honesty import _finding
from honest_test._util import _choose, _pick, _read_or
from honest_test.analyze import _convert_numbers, _numeric_steps, classify_mutant_result, parse_source, resolve_supplied_config, source_mutants
from honest_test.generate import adversarial_neighbors, enumerate_sets, enumerate_test_cases, generate_scaffolding
from honest_test.honesty import (
    body_findings,
    chain_contract_findings,
    invoke_probe,
    monitor_findings,
    mutation_findings,
    purity_findings,
    run_idempotency_check,
    run_auth_honesty_check,
    read_monitored_link,
    server_rejection,
)
from honest_test.machines import test_adversarial_state_machine, test_invalid_transitions, test_valid_transitions
from honest_test.mutation_spans import apply_verified_mutation, build_mutation_span_index, plan_mutation_run
from honest_test.predicate_analysis import classify_predicate, enumerate_lengths, fibonacci_sequence, supplied_cases
from honest_test.persist_components import run_startup_isolation_check, test_css_isolation, test_route_isolation
from honest_test.quality import _quality_findings, _quality_limits
from honest_test.report import (
    build_coverage_report,
    build_run_report,
    coverage_ratio,
    render_report,
)

NONDETERMINISTIC_CALLS = (
    "time.time", "time.time_ns", "time.monotonic", "time.perf_counter", "time.process_time", "time.sleep",
    "random.random", "random.randint", "random.getrandbits", "random.choice", "random.randrange",
    "secrets.choice", "secrets.randbelow", "secrets.randbits", "secrets.token_bytes", "secrets.token_hex", "secrets.token_urlsafe",
    "uuid.uuid1", "uuid.uuid3", "uuid.uuid4", "uuid.uuid5", "os.urandom",
    "os.getenv", "os.getlogin", "os.getpid", "os.getppid", "os.getcwd", "os.uname", "os.environ.get", "getpass.getuser",
    "platform.machine", "platform.node", "platform.release", "platform.system", "platform.version", "platform.python_version",
    "threading.current_thread", "threading.get_ident", "threading.active_count",
    "multiprocessing.current_process", "multiprocessing.cpu_count",
    "asyncio.get_event_loop", "asyncio.current_task",
    "id",
)


# ---- readers ---------------------------------------------------------------


# inherits: hd=python/honest-test/honest-test.hd::read_source -> feature=specs/features/honest-test.feature::read_source pulls one source file's text from disk -> test=python/honest-test/conformance/probe_read_source.py::probe_read_source
# hd: read_source
def read_source(path):
    """Pull one source file's complete text from disk (section 11)."""
    return Path(path).read_text(encoding="utf-8")


# inherits: hd=python/honest-test/honest-test.hd::read_config -> feature=specs/features/honest-test.feature::read_config reads honest-test.toml and decodes it to a plain table -> test=python/honest-test/conformance/probe_read_config.py::probe_read_config
# hd: read_config
def read_config(path):
    """Read honest-test.toml once and decode it to the plain parsed table; the empty table
    when the file does not exist (sections 3.6, 10)."""
    source = Path(path)
    return _pick(source.exists(), lambda: tomllib.loads(source.read_text(encoding="utf-8")), lambda: {})


# inherits: hd=python/honest-test/honest-test.hd::read_template -> feature=specs/features/honest-test.feature::read_template reads one shipped step-library template file -> test=python/honest-test/conformance/probe_read_template.py::probe_read_template
# hd: read_template
def read_template(path):
    """Read one shipped step-library template file's complete text (sections 8.2, 8.4,
    8.6)."""
    return Path(path).read_text(encoding="utf-8")


# inherits: hd=python/honest-test/honest-test.hd::load_under_test -> feature=specs/features/honest-test.feature::load_under_test reloads identical stems from the selected source directory -> test=python/honest-test/conformance/probe_load_under_test_distinct_directories.py::probe_load_under_test_distinct_directories
# inherits: hd=python/honest-test/honest-test.hd::load_under_test -> feature=specs/features/honest-test.feature::load_under_test restores process import state after a failed import -> test=python/honest-test/conformance/probe_load_under_test_failed_import.py::probe_load_under_test_failed_import
# hd: load_under_test
def load_under_test(src_dir):
    """Import each module under src/ and read its live declarations (section 11): the
    vocabularies, bindings, links, link declarations, chains, machines, schemas, components,
    providers and gates. Loading runs each module's own top-level code, so this is a
    boundary."""
    stems = _module_stems(_module_files(src_dir))
    modules = _import_modules(src_dir, stems)
    return _read_declarations(_module_inventory(src_dir, modules))


# inherits: hd=python/honest-test/honest-test.hd::_module_files -> feature=python/honest-test/features/honest-test.feature::_module_files lists Python sources -> test=python/honest-test/conformance/probe_load_under_test.py::probe_load_under_test
# hd: _module_files
def _module_files(src_dir):
    return Path(src_dir).glob("*.py")


# inherits: hd=python/honest-test/honest-test.hd::_module_stems -> feature=python/honest-test/features/honest-test.feature::_module_stems orders imports by path -> test=python/honest-test/conformance/probe_load_under_test.py::probe_load_under_test
# hd: _module_stems
def _module_stems(paths):
    return [path.stem for path in sorted(paths)]


# inherits: hd=python/honest-test/honest-test.hd::_import_modules -> feature=python/honest-test/features/honest-test.feature::_import_modules restores the import environment -> test=python/honest-test/conformance/probe_load_under_test_failed_import.py::probe_load_under_test_failed_import
# hd: _import_modules
def _import_modules(src_dir, stems):
    cached_modules = dict()
    for stem in filter(sys.modules.__contains__, stems):
        cached_modules[stem] = sys.modules[stem]
    original_path = sys.path
    original_entries = list(original_path)
    try:
        for stem in stems:
            sys.modules.pop(stem, None)
        original_path.insert(0, str(src_dir))
        return list(map(importlib.import_module, stems))
    finally:
        for stem in stems:
            sys.modules.pop(stem, None)
        sys.modules.update(cached_modules)
        original_path[:] = original_entries
        sys.path = original_path



# inherits: hd=python/honest-test/honest-test.hd::_read_declarations -> feature=python/honest-test/features/honest-test.feature::_read_declarations reads available adjacent declarations -> test=python/honest-test/conformance/probe_load_under_test.py::probe_load_under_test
# hd: _read_declarations
def _read_declarations(steps):
    source = None
    while (request := steps.send(source))[0] is not None:
        path = request[0]
        source = None
        match path.is_file():
            case True:
                source = path.read_text(encoding="utf-8")
    return request[1]


# inherits: hd=python/honest-test/honest-test.hd::_module_inventory -> feature=python/honest-test/features/honest-test.feature::_module_inventory combines live metadata with exposed components -> test=python/honest-test/conformance/probe_load_under_test.py::probe_load_under_test
# hd: _module_inventory
def _module_inventory(src_dir, modules):
    attributes = [value for module in modules for value in vars(module).values()]
    registries = filter(lambda value: isinstance(value, Mapping) and set(value) == {"provider"}, attributes)
    providers = []
    for provider in map(registered_provider, registries):
        match provider is not NOTHING and not is_fault(validate_provider(provider)):
            case True:
                match any(map(lambda known: known is provider, providers)):
                    case False:
                        providers.append(provider)
    declared_components = []
    for module in modules:
        declaration = Path(src_dir) / f"{module.__name__}.hd"
        source = yield declaration, None
        match source:
            case str():
                root = parse_root_node(source.encode("utf-8"), "hd")
                exposes = filter(lambda node: node.type == "expose_decl", walk(root))
                for node in exposes:
                    match node.child_by_field_name("kind").text:
                        case b"component":
                            name = node.child_by_field_name("name").text.decode("utf-8")
                            declared_components.append(vars(module)[name])
    marked_components = filter(
        lambda value: isinstance(value, Mapping) and bool(value.get("__honest_component__")),
        attributes,
    )
    components = []
    for component in (*declared_components, *marked_components):
        match any(map(lambda known: known is component, components)):
            case False:
                components.append(component)
    links = list(filter(is_link, attributes))
    vocabularies = list(filter(lambda value: hasattr(value, "get") and "base_types" in value, attributes))
    machines = list(filter(lambda value: hasattr(value, "get") and "transitions" in value and "states" in value, attributes))
    named_chains = [
        (module.__name__, name, value) for module in modules
        for name, value in filter(lambda item: is_chain(item[1]), vars(module).items())
    ]
    chains = [value for _, _, value in named_chains]

    # inherits: hd=python/honest-test/honest-test.hd::_contract -> feature=specs/features/honest-test.feature::_contract builds a link contract row from the declared chain metadata -> test=python/honest-test/conformance/probe_load_under_test.py::probe_load_under_test
    # hd: _contract
    def _contract(module, name, chain):
        chain_links = chain_meta(chain)["links"]
        pending = list(reversed(chain_links))
        flattened = []
        while pending:
            link = pending.pop()
            match is_chain(link):
                case True:
                    pending.extend(reversed(chain_meta(link)["links"]))
                case _:
                    flattened.append(link)
        upstream = link_meta(next(iter(flattened), None))
        return {
            "name": name, "module": module, "links": chain_links,
            "vocab": _read_or(upstream, "accepts", None),
            "binding": _read_or(upstream, "binds", None) or {},
            "boundary": any(map(lambda link: _read_or(link_meta(link), "boundary", False), flattened)),
        }

    yield None, {
        "vocabularies": vocabularies,
        "bindings": [],
        "links": links,
        "link_declarations": [link_meta(link) for link in links],
        "chains": chains,
        "chain_declarations": [_contract(module, name, chain) for module, name, chain in named_chains],
        "machines": machines,
        "schemas": [],
        "components": components,
        "providers": providers,
        "gates": [],
    }


_MUTATION_DEFAULTS = {
    "memory_limit_bytes": 536_870_912,
    "sample_interval_seconds": 0.05,
    "capture_limit_bytes": 1_048_576,
}
_MUTATION_DEADLINE_SECONDS = 15


# inherits: hd=python/honest-test/honest-test.hd::_validate_mutation_bounds -> feature=specs/features/honest-test.feature::_validate_mutation_bounds validates positive integer byte limits and a positive finite sampling interval -> test=python/honest-test/conformance/probe_mutation_memory_bound.py::run
# hd: _validate_mutation_bounds
def _validate_mutation_bounds(memory_limit_bytes, sample_interval_seconds, capture_limit_bytes):
    limits = (memory_limit_bytes, capture_limit_bytes)
    valid_bytes = all(type(value) is int and value > 0 for value in limits)
    valid_interval = (
        type(sample_interval_seconds) in (int, float)
        and 0 < sample_interval_seconds < math.inf
    )
    return _pick(
        valid_bytes and valid_interval,
        lambda: None,
        lambda: type_fault(
            "invalid_mutation_bounds",
            "Use positive integer byte limits and a positive finite sample interval.",
            "server", [], {},
        ),
    )


_PROCESS_ERRORS = (OSError, ValueError, subprocess.SubprocessError)
_SPAWN_ERRORS = (OSError, ValueError)


# inherits: hd=python/honest-test/honest-test.hd::_wait_flags -> feature=python/honest-test/features/honest-test.feature::_wait_flags requests nonblocking exit observation without reaping -> test=python/honest-test/conformance/probe_mutation_group_ownership.py::probe_group_ownership
# hd: _wait_flags
def _wait_flags():
    return os.WEXITED | os.WNOHANG | os.WNOWAIT


# inherits: hd=python/honest-test/honest-test.hd::_rss_rows -> feature=python/honest-test/features/honest-test.feature::_rss_rows decodes row pairs from ps -> test=python/honest-test/conformance/probe_mutation_memory_bound.py::probe_sampler_errors_and_deadline
# hd: _rss_rows
def _rss_rows(output):
    return [(int(pgid), int(kib)) for pgid, kib in map(bytes.split, output.splitlines())]


# inherits: hd=python/honest-test/honest-test.hd::_sample_steps -> feature=python/honest-test/features/honest-test.feature::_sample_steps sums resident memory for the selected group -> test=python/honest-test/conformance/probe_mutation_memory_bound.py::probe_sampler_errors_and_deadline
# hd: _sample_steps
def _sample_steps(group, timeout):
    result = yield ["ps", "-axo", "pgid=,rss="], timeout, group, _rss_rows
    match result:
        case subprocess.TimeoutExpired():
            yield type_fault("sample_timeout", "The process sampler exhausted its deadline.", "server", [], {})
        case Exception():
            yield _unbounded_child(f"Could not sample process-group memory: {result}")
        case rows:
            pgid = yield
            resident = [kib * 1024 for _, kib in filter(lambda row: row[0] == pgid, rows)]
            yield _pick(bool(resident), lambda: sum(resident), lambda: None)


# inherits: hd=python/honest-test/honest-test.hd::_sample_group_rss -> feature=specs/features/honest-test.feature::_sample_group_rss reads and sums ps resident KiB for the requested process group and returns bytes -> test=python/honest-test/conformance/probe_mutation_memory_bound.py::run
# hd: _sample_group_rss
def _sample_group_rss(steps):
    """Return summed RSS in bytes and None when the group has no rows."""
    command, timeout, group, decode = next(steps)
    try:
        result = subprocess.run(command, capture_output=True, check=True, timeout=timeout)
        pgid = _pick(group is None, os.getpgrp, lambda: group)
        rows = decode(result.stdout)
    except _PROCESS_ERRORS as error:
        return steps.send(error)
    steps.send(rows)
    return steps.send(pgid)


# inherits: hd=python/honest-test/honest-test.hd::_unbounded_child -> feature=specs/features/honest-test.feature::_unbounded_child builds the explicit Fault returned when sampling cannot be maintained -> test=python/honest-test/conformance/probe_mutation_memory_bound.py::run
# hd: _unbounded_child
def _unbounded_child(message):
    return type_fault("unbounded_child", message, "server", [], {})


# inherits: hd=python/honest-test/honest-test.hd::_mutation_child_exited -> feature=specs/features/honest-test.feature::_mutation_child_exited observes death without reaping the group leader -> test=python/honest-test/conformance/probe_mutation_group_ownership.py::probe_group_ownership
# hd: _mutation_child_exited
def _mutation_child_exited(child, flags):
    return os.waitid(os.P_PID, child.pid, flags) is not None


# inherits: hd=python/honest-test/honest-test.hd::_stop_mutation_group -> feature=specs/features/honest-test.feature::_stop_mutation_group reports a refused signal for an owned group -> test=python/honest-test/conformance/probe_mutation_group_ownership.py::probe_refused_group_signal
# inherits: hd=python/honest-test/honest-test.hd::_stop_mutation_group -> feature=specs/features/honest-test.feature::_stop_mutation_group requires the pinned leader and only zombie group members -> test=python/honest-test/conformance/probe_mutation_group_ownership.py::probe_quiescent_group
# hd: _stop_mutation_group
def _stop_mutation_group(child):
    return _reap_group(child, _cleanup_steps(child.pid))


# inherits: hd=python/honest-test/honest-test.hd::_group_states -> feature=python/honest-test/features/honest-test.feature::_group_states filters process states to the owned group -> test=python/honest-test/conformance/probe_mutation_group_ownership.py::probe_quiescent_group
# hd: _group_states
def _group_states(output, leader):
    rows = [(int(pid), int(pgid), state) for pid, pgid, state in map(str.split, output.splitlines())]
    return {pid: state for pid, _, state in filter(lambda row: row[1] == leader, rows)}


# inherits: hd=python/honest-test/honest-test.hd::_cleanup_steps -> feature=python/honest-test/features/honest-test.feature::_cleanup_steps requires evidence before clearing a signal refusal -> test=python/honest-test/conformance/probe_mutation_group_ownership.py::probe_quiescent_group
# hd: _cleanup_steps
def _cleanup_steps(pid):
    refusal = None
    status = yield "observe", _wait_flags()
    match status:
        case OSError():
            refusal = str(status)
        case _:
            signal_result = yield "signal"
            match signal_result:
                case ProcessLookupError():
                    status = yield "kill"
                case OSError():
                    refusal = str(signal_result)
                    status = yield "observe", _wait_flags()
                    match signal_result, status:
                        case PermissionError(), None:
                            pass
                        case PermissionError(), OSError():
                            pass
                        case PermissionError(), _:
                            group = yield "inspect", ["/bin/ps", "-axo", "pid=,pgid=,stat="], _group_states
                            match group:
                                case Exception():
                                    refusal = f"{refusal}; process table: {group}"
                                case _:
                                    match pid in group and all(state.startswith("Z") for state in group.values()):
                                        case True:
                                            refusal = None
                    match refusal is not None and not isinstance(status, OSError):
                        case True:
                            status = yield "kill"
            match status:
                case OSError():
                    pass
                case _:
                    status = yield "wait"
            match status:
                case OSError():
                    refusal = _pick(refusal is None, lambda: str(status), lambda: f"{refusal}; child cleanup: {status}")
    yield None, _pick(
        refusal is None,
        lambda: None,
        lambda: type_fault("mutation_cleanup_failed", f"Could not stop the bounded source group: {refusal}", "server", [], {}),
    )


# inherits: hd=python/honest-test/honest-test.hd::_reap_group -> feature=python/honest-test/features/honest-test.feature::_reap_group reaps a leader after a refused group signal -> test=python/honest-test/conformance/probe_mutation_group_ownership.py::probe_refused_group_signal
# hd: _reap_group
def _reap_group(child, steps):
    result = None
    while True:
        request = steps.send(result)
        try:
            match request:
                case "observe", flags:
                    result = os.waitid(os.P_PID, child.pid, flags)
                case "signal":
                    result = os.killpg(child.pid, signal.SIGKILL)
                case "kill":
                    result = child.kill()
                case "wait":
                    result = child.wait()
                case "inspect", command, decode:
                    table = subprocess.run(command, capture_output=True, text=True, check=True, timeout=1)
                    result = decode(table.stdout, child.pid)
                case _:
                    return request[1]
        except _PROCESS_ERRORS as error:
            result = error


# inherits: hd=python/honest-test/honest-test.hd::_read_mutation_events -> feature=specs/features/honest-test.feature::_read_mutation_events reads the ready child streams -> test=python/honest-test/conformance/probe_mutation_memory_bound.py::probe_capture_and_configuration
# hd: _read_mutation_events
def _read_mutation_events(selector, timeout):
    return selector.select(timeout)


# inherits: hd=python/honest-test/honest-test.hd::_read_chunk -> feature=python/honest-test/features/honest-test.feature::_read_chunk reads one ready stream -> test=python/honest-test/conformance/probe_mutation_memory_bound.py::probe_capture_and_configuration
# hd: _read_chunk
def _read_chunk(key):
    return os.read(key.fd, io.DEFAULT_BUFFER_SIZE)


# inherits: hd=python/honest-test/honest-test.hd::_mutation_due -> feature=specs/features/honest-test.feature::_mutation_due includes the exact cutoff -> test=python/honest-test/conformance/probe_mutation_memory_bound.py::probe_released_bounds
# hd: _mutation_due
def _mutation_due(now, cutoff):
    return now >= cutoff


# inherits: hd=python/honest-test/honest-test.hd::_memory_ceiling_exceeded -> feature=specs/features/honest-test.feature::_memory_ceiling_exceeded permits equality with the ceiling -> test=python/honest-test/conformance/probe_mutation_memory_bound.py::probe_released_bounds
# hd: _memory_ceiling_exceeded
def _memory_ceiling_exceeded(resident_bytes, ceiling_bytes):
    return resident_bytes > ceiling_bytes


# inherits: hd=python/honest-test/honest-test.hd::_observe_mutation_child -> feature=specs/features/honest-test.feature::_observe_mutation_child drains the streams and records either completion, deadline, or sampled memory evidence -> test=python/honest-test/conformance/probe_mutation_memory_bound.py::run
# hd: _observe_mutation_child
def _observe_mutation_child(memory_limit_bytes, sample_interval_seconds, capture_limit_bytes, deadline_seconds):
    # inherits: hd=python/honest-test/honest-test.hd::_observation_steps -> feature=python/honest-test/features/honest-test.feature::_observation_steps requests a sample at the cutoff -> test=python/honest-test/conformance/probe_mutation_observation_steps.py::probe_sampler_timeout
    # hd: _observation_steps
    def _observation_steps(memory_limit_bytes, sample_interval_seconds, capture_limit_bytes, deadline_seconds):
        buffers = (bytearray(), bytearray())
        started = yield "clock", ()
        deadline = started + deadline_seconds
        next_sample = started + sample_interval_seconds
        while (yield "registered", ()) or not (yield "exited", ()):
            now = yield "clock", ()
            match _mutation_due(now, deadline):
                case True:
                    return {"output": "", "completed": False}
            match _mutation_due(now, next_sample):
                case True:
                    rss = yield "rss", (deadline - now,)
                    match rss:
                        case {"code": "sample_timeout"}:
                            return {"output": "", "completed": False}
                        case {"code": _}:
                            return rss
                        case None:
                            match (yield "exited", ()):
                                case False:
                                    return (yield "unbounded", ("The sampler cannot observe the running source group.",))
                        case _:
                            match _memory_ceiling_exceeded(rss, memory_limit_bytes):
                                case True:
                                    return {"output": "", "completed": False, "memory_limit": {
                                        "observed_bytes": rss, "ceiling_bytes": memory_limit_bytes,
                                    }}
                    next_sample = now + sample_interval_seconds
            wait = max(0, min(next_sample, deadline) - (yield "clock", ()))
            for key, block in (yield "events", (wait,)):
                match bool(block):
                    case True:
                        buffer = buffers[key.data]
                        buffer.extend(block[:max(0, capture_limit_bytes - len(buffer))])
                    case _:
                        yield "unregister", (key.fileobj,)
        stdout, stderr = (buffer.decode("utf-8", errors="replace") for buffer in buffers)
        return {"output": stdout + stderr, "completed": True}

    return _observation_steps(memory_limit_bytes, sample_interval_seconds, capture_limit_bytes, deadline_seconds)


# inherits: hd=python/honest-test/honest-test.hd::_supports_mutation_sampling -> feature=specs/features/honest-test.feature::_supports_mutation_sampling recognizes the supported platforms -> test=python/honest-test/conformance/probe_mutation_memory_bound.py::probe_released_bounds
# hd: _supports_mutation_sampling
def _supports_mutation_sampling(platform):
    return platform in {"darwin", "linux"}


# inherits: hd=python/honest-test/honest-test.hd::_check_mutation_sampling -> feature=specs/features/honest-test.feature::_check_mutation_sampling verifies platform and process group sampling before launch -> test=python/honest-test/conformance/probe_mutation_memory_bound.py::probe_sampler_scope
# hd: _check_mutation_sampling
def _check_mutation_sampling(rss):
    match rss:
        case {"code": "sample_timeout", "message": message}:
            return _unbounded_child(message)
        case {"code": _}:
            return rss
        case None | 0:
            return _unbounded_child("No supported sampler can observe this process group.")
    return None


# inherits: hd=python/honest-test/honest-test.hd::_start_mutation_child -> feature=specs/features/honest-test.feature::_start_mutation_child starts the source in an isolated group -> test=python/honest-test/conformance/probe_mutation_memory_bound.py::probe_memory_limit
# hd: _start_mutation_child
def _start_mutation_child(command):
    try:
        return subprocess.Popen(command, start_new_session=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    except _SPAWN_ERRORS as error:
        return error


# inherits: hd=python/honest-test/honest-test.hd::_child_command -> feature=python/honest-test/features/honest-test.feature::_child_command prepares the isolated source command -> test=python/honest-test/conformance/probe_mutation_memory_bound.py::probe_sampler_errors_and_deadline
# hd: _child_command
def _child_command(executable, source):
    return [executable, "-I", "-c", source]


# inherits: hd=python/honest-test/honest-test.hd::_launch_bounded_child -> feature=specs/features/honest-test.feature::_launch_bounded_child launches and reaps the sampled source process -> test=python/honest-test/conformance/probe_mutation_memory_bound.py::probe_memory_limit
# hd: _launch_bounded_child
def _launch_bounded_child(source, bounds, *, deadline_seconds, include_exit_status=False):
    child = _start_mutation_child(_child_command(sys.executable, source))
    match child:
        case Exception():
            return _unbounded_child(f"Could not start a bounded source process: {child}")
        case {"code": _}:
            return child
    try:
        with selectors.DefaultSelector() as selector:
            selector.register(child.stdout, selectors.EVENT_READ, 0)
            selector.register(child.stderr, selectors.EVENT_READ, 1)
            readers = {
                "clock": time.monotonic,
                "registered": selector.get_map,
                "exited": lambda: _mutation_child_exited(child, _wait_flags()),
                "rss": lambda timeout: _sample_group_rss(_sample_steps(child.pid, timeout)),
                "events": lambda wait: [(key, _read_chunk(key)) for key, _ in _read_mutation_events(selector, wait)],
                "unregister": selector.unregister,
                "unbounded": _unbounded_child,
            }

            # inherits: hd=python/honest-test/honest-test.hd::include_observation -> feature=python/honest-test/features/honest-test.feature::include_observation passes back the completed observation -> test=python/honest-test/conformance/probe_mutation_memory_bound.py::probe_deadline_and_group_cleanup
            # hd: include_observation
            def include_observation(steps):
                yield None, (yield from steps)

            steps = _observe_mutation_child(**bounds, deadline_seconds=deadline_seconds)
            program = include_observation(steps)
            result = None
            while (request := program.send(result))[0] is not None:
                operation, args = request
                result = readers[operation](*args)
            observation = request[1]
    finally:
        cleanup = _reap_group(child, _cleanup_steps(child.pid))
        child.stdout.close()
        child.stderr.close()
    match cleanup:
        case None:
            match include_exit_status and observation.get("completed") is True:
                case True:
                    return {**observation, "exit_status": child.returncode}
            return observation
        case _:
            return cleanup


# inherits: hd=python/honest-test/honest-test.hd::run_mutant_suite -> feature=specs/features/honest-test.feature::run_mutant_suite runs one source through the conformance suite out of process -> test=python/honest-test/conformance/probe_mutation_memory_bound.py::run
# hd: run_mutant_suite
def run_mutant_suite(source, **settings):
    """Observe an isolated child through the deadline and sampled process-group memory bound."""
    bounds = {**_MUTATION_DEFAULTS, **settings}
    invalid = _validate_mutation_bounds(**bounds)
    match invalid is not None:
        case True:
            return invalid
    unavailable = _check_mutation_sampling(_pick(
        _supports_mutation_sampling(sys.platform),
        lambda: _sample_group_rss(_sample_steps(None, _MUTATION_DEADLINE_SECONDS)),
        lambda: None,
    ))
    return _pick(unavailable is not None, lambda: unavailable, lambda: _launch_bounded_child(source, bounds, deadline_seconds=_MUTATION_DEADLINE_SECONDS))


# inherits: hd=python/honest-test/honest-test.hd::io_monitor -> feature=specs/features/honest-test.feature::io_monitor records the link's I/O calls while leaving its result unchanged -> test=python/honest-test/conformance/probe_io_monitor.py::probe_io_monitor
# hd: io_monitor
def io_monitor(link, test_manifest):
    """The boundary-isolation monitor (section 4.4), the kind=io plug run_suite injects into
    verify_under_monitor. Record-and-restore instrumentation: it patches the known I/O
    functions so each records its own call name and then delegates to the real function, runs
    the link once, and restores every original in a finally — so the patch never leaks and no
    result changes. It returns the list of detected I/O call names, empty when the link did no
    I/O. All six targets — open, print, input and the three sys streams — are patched the one
    uniform way."""
    record = []

    # inherits: hd=python/honest-test/honest-test.hd::_wrap -> feature=specs/features/honest-test.feature::_wrap builds a wrapper that records the call name and delegates to the original -> test=python/honest-test/conformance/probe_io_monitor.py::probe_io_monitor
    # hd: _wrap
    def _wrap(name, original):
        # inherits: hd=python/honest-test/honest-test.hd::_recording -> feature=specs/features/honest-test.feature::_recording records a monitored call and delegates with the original arguments -> test=python/honest-test/conformance/probe_io_monitor.py::probe_io_monitor
        # hd: _recording
        def _recording(*args, **kwargs):
            record.append(name)
            return original(*args, **kwargs)
        return _recording

    # inherits: hd=python/honest-test/honest-test.hd::_install -> feature=specs/features/honest-test.feature::_install installs recording wrappers while retaining the original attributes for restoration -> test=python/honest-test/conformance/probe_io_monitor.py::probe_io_monitor
    # hd: _install
    def _install(owner, attr, wrapper):
        setattr(owner, attr, wrapper)

    # inherits: hd=python/honest-test/honest-test.hd::_restore -> feature=specs/features/honest-test.feature::_restore restores the original monitored attributes -> test=python/honest-test/conformance/probe_io_monitor.py::probe_io_monitor
    # hd: _restore
    def _restore(saved):
        for owner, attr, original in saved:
            setattr(owner, attr, original)
        return None

    targets = [
        (builtins, "open", "builtins.open"),
        (builtins, "print", "builtins.print"),
        (builtins, "input", "builtins.input"),
        (sys.stdout, "write", "sys.stdout.write"),
        (sys.stderr, "write", "sys.stderr.write"),
        (sys.stdin, "read", "sys.stdin.read"),
    ]

    saved = []
    for owner, attr, name in targets:
        original = getattr(owner, attr)
        _install(owner, attr, _wrap(name, original))
        saved.append((owner, attr, original))
    try:
        _invoke_monitored(link, test_manifest)
    finally:
        _restore(saved)
    return record


# inherits: hd=python/honest-test/honest-test.hd::_invoke_monitored -> feature=python/honest-test/features/honest-test.feature::_invoke_monitored runs the instrumented link once -> test=python/honest-test/conformance/probe_io_monitor.py::probe_io_monitor
# hd: _invoke_monitored
def _invoke_monitored(link, test_manifest):
    link(test_manifest)


_OPTIONAL_OS_CALLS = {"os.getlogin", "os.uname"}


# inherits: hd=python/honest-test/honest-test.hd::_available_call_target -> feature=specs/features/honest-test.feature::_available_call_target permits absent platform-specific bindings only -> test=python/honest-test/conformance/probe_call_monitor.py::probe_call_monitor
# hd: _available_call_target
def _available_call_target(target):
    name, owner, attr = target
    return name not in _OPTIONAL_OS_CALLS or hasattr(owner, attr)


# inherits: hd=python/honest-test/honest-test.hd::call_monitor -> feature=specs/features/honest-test.feature::call_monitor records the link's non-deterministic calls while leaving its result unchanged -> test=python/honest-test/conformance/probe_call_monitor.py::probe_call_monitor
# hd: call_monitor
def call_monitor(link, test_manifest):
    """Record concrete section 4.5 calls while preserving their behavior and bindings."""
    record = []
    saved = []

    # inherits: hd=python/honest-test/honest-test.hd::_wrap_call -> feature=specs/features/honest-test.feature::_wrap_call creates a forwarding wrapper for the concrete target -> test=python/honest-test/conformance/probe_call_monitor.py::probe_call_monitor
    # hd: _wrap_call
    def _wrap_call(name, original):
        # inherits: hd=python/honest-test/honest-test.hd::_record_call -> feature=specs/features/honest-test.feature::_record_call records the published name and forwards the call -> test=python/honest-test/conformance/probe_call_monitor.py::probe_call_monitor
        # hd: _record_call
        def _record_call(*args, **kwargs):
            record.append(name)
            return original(*args, **kwargs)
        return _record_call

    # inherits: hd=python/honest-test/honest-test.hd::_call_target -> feature=specs/features/honest-test.feature::_call_target resolves builtins, module attributes and the environment mapping method -> test=python/honest-test/conformance/probe_call_monitor.py::probe_call_monitor
    # hd: _call_target
    def _call_target(owner):
        match owner:
            case "":
                return builtins
            case "os.environ":
                return importlib.import_module("os").environ
            case _:
                return importlib.import_module(owner)

    # inherits: hd=python/honest-test/honest-test.hd::_install_calls -> feature=specs/features/honest-test.feature::_install_calls installs wrappers and saves binding ownership for restoration -> test=python/honest-test/conformance/probe_call_monitor.py::probe_call_monitor
    # hd: _install_calls
    def _install_calls(owner, attr, wrapper):
        setattr(owner, attr, wrapper)

    # inherits: hd=python/honest-test/honest-test.hd::_restore_calls -> feature=specs/features/honest-test.feature::_restore_calls restores bindings in reverse order and removes inherited-method overrides -> test=python/honest-test/conformance/probe_call_monitor.py::probe_call_monitor
    # hd: _restore_calls
    def _restore_calls():
        for owner, attr, original, direct in reversed(saved):
            match direct:
                case True:
                    setattr(owner, attr, original)
                case _:
                    delattr(owner, attr)

    targets = []
    for name in NONDETERMINISTIC_CALLS:
        module, _, attr = name.rpartition(".")
        targets.append((name, _call_target(module), attr))
    available = filter(_available_call_target, targets)
    try:
        for name, owner, attr in available:
            original = getattr(owner, attr)
            direct = attr in vars(owner)
            _install_calls(owner, attr, _wrap_call(name, original))
            saved.append((owner, attr, original, direct))
        _invoke_monitored(link, test_manifest)
    finally:
        _restore_calls()
    return record


# ---- doors -----------------------------------------------------------------


# inherits: hd=python/honest-test/honest-test.hd::run_cli -> feature=specs/features/honest-test.feature::run_cli opens the CLI door and drives the whole run -> test=python/honest-test/conformance/probe_run_cli.py::probe_run_cli
# hd: run_cli
def run_cli(src_dir):
    """The CLI door (section 11): hand src_dir to run_suite and return what it returned —
    the assembled RunReport, or the Fault run_suite passed outward. Raises nothing."""
    return run_suite(src_dir)


# inherits: hd=python/honest-test/honest-test.hd::check_test_body -> feature=specs/features/honest-test.feature::check_test_body refuses a test body that rebinds a call target -> test=python/honest-test/conformance/probe_check_test_body.py::probe_check_test_body
# hd: check_test_body
def check_test_body(collector):
    """The pytest collection-time hook (section 4.8): read the collected module's source
    through the injected collector, run the pure verdict, and return the rejections —
    raising collection_failure when the list is non-empty, so a test body that rebinds a
    call target at runtime does not run."""
    source = collector.path.read_text(encoding="utf-8")
    verdict = _collection_verdict(source)
    match verdict:
        case str():
            raise RuntimeError(verdict)
    return verdict


# inherits: hd=python/honest-test/honest-test.hd::_collection_verdict -> feature=python/honest-test/features/honest-test.feature::_collection_verdict reports both rebinding sites -> test=python/honest-test/conformance/probe_check_test_body.py::probe_check_test_body
# hd: _collection_verdict
def _collection_verdict(source):
    findings = body_findings(parse_source(source))
    return _pick(bool(findings), lambda: _collection_message(findings), lambda: findings)


# inherits: hd=python/honest-test/honest-test.hd::_collection_message -> feature=python/honest-test/features/honest-test.feature::_collection_message formats ordered rejection sites -> test=python/honest-test/conformance/probe_check_test_body.py::probe_check_test_body
# hd: _collection_message
def _collection_message(findings):
    sites = "; ".join(f"{finding['location']}: {finding['message']}" for finding in findings)
    return f"collection_failure: {sites}"


# inherits: hd=python/honest-test/honest-test.hd::run_body_check -> feature=specs/features/honest-test.feature::run_body_check reports runtime rebinding in supplied source -> test=python/honest-test/conformance/probe_run_body_check_runtime_rebinding.py::probe_run_body_check_runtime_rebinding
# inherits: hd=python/honest-test/honest-test.hd::run_body_check -> feature=specs/features/honest-test.feature::run_body_check runs the test-body verdict over one collected module's source -> test=python/honest-test/conformance/probe_run_body_check.py::probe_run_body_check
# hd: run_body_check
def run_body_check(source):
    """Run the test-body verdict over one collected module's source (section 4.8)."""
    return body_findings(parse_source(source))


# inherits: hd=python/honest-test/honest-test.hd::run_suite -> feature=specs/features/honest-test.feature::run_suite drives the whole CLI run from source directory to report -> test=python/honest-test/conformance/probe_run_suite.py::probe_run_suite
# inherits: hd=python/honest-test/honest-test.hd::run_suite -> feature=specs/features/honest-test.feature::run_suite applies exact mutation spans in source with non-ASCII characters -> test=python/honest-test/conformance/probe_run_suite.py::probe_run_suite_non_ascii_mutation_spans
# inherits: hd=python/honest-test/honest-test.hd::run_suite -> feature=specs/features/honest-test.feature::run_suite returns a parse Fault before importing any module -> test=python/honest-test/conformance/probe_run_suite.py::probe_run_suite_parse_fault_before_import
# inherits: hd=python/honest-test/honest-test.hd::run_suite -> feature=specs/features/honest-test.feature::run_suite warns at most once per link and effect kind across every generated input -> test=python/honest-test/conformance/probe_run_suite_4t5.py::probe_run_suite_4t5
# hd: run_suite
def run_suite(src_dir):
    """Drive the whole CLI run over a source directory (section 11): resolve the config,
    read and parse each source, and when every file parses, load the modules and drive the
    pure core — enumerate, measure coverage, tally mutation, assemble the RunReport, print
    it and write coverage.json. A file that does not parse comes back as the Fault
    source_mutants answered, passed outward rather than swallowed."""
    # inherits: hd=python/honest-test/honest-test.hd::_is_fault -> feature=specs/features/honest-test.feature::_is_fault recognizes a source diagnostic with its problem field -> test=python/honest-test/conformance/probe_run_suite.py::probe_run_suite
    # hd: _is_fault
    def _is_fault(value):
        return "problem" in value

    # inherits: hd=python/honest-test/honest-test.hd::_first_fault -> feature=specs/features/honest-test.feature::_first_fault finds the first source diagnostic in input order -> test=python/honest-test/conformance/probe_run_suite.py::probe_run_suite
    # hd: _first_fault
    def _first_fault(sources):
        return min(filter(lambda pair: _is_fault(pair[1]), sources), key=lambda pair: "numeric_cause" in pair[1], default=None)

    # inherits: hd=python/honest-test/honest-test.hd::_vocab_coverage -> feature=specs/features/honest-test.feature::_vocab_coverage computes coverage for each live vocabulary -> test=python/honest-test/conformance/probe_run_suite_cwu.py::probe_run_suite_cwu
    # hd: _vocab_coverage
    def _vocab_coverage(live):
        counts = map(lambda vocab: len(enumerate_sets(vocab)), live["vocabularies"])
        return {str(index): coverage_ratio(count, count) for index, count in enumerate(counts)}

    # inherits: hd=python/honest-test/honest-test.hd::_mutation_tally -> feature=specs/features/honest-test.feature::_mutation_tally runs the baseline and candidate in order, tracking catches and memory-limited observations -> test=python/honest-test/conformance/probe_mutation_memory_cli.py::run
    # hd: _mutation_tally
    def _mutation_tally(sources):
        caught = 0
        total = 0
        undecided = []
        active = list(filter(lambda source: bool(source[2]), sources))
        match bool(active):
            case True:
                unavailable = _check_mutation_sampling(_pick(
                    _supports_mutation_sampling(sys.platform),
                    lambda: _sample_group_rss(_sample_steps(None, _MUTATION_DEADLINE_SECONDS)),
                    lambda: None,
                ))
                match unavailable is not None:
                    case True:
                        return unavailable
        baselines = []
        for path, text, mutants in active:
            baseline = _launch_bounded_child(text, bounds, deadline_seconds=_MUTATION_DEADLINE_SECONDS, include_exit_status=True)
            match is_fault(baseline):
                case True:
                    return baseline
            match baseline:
                case {"exit_status": status, "output": output}:
                    match status != 0:
                        case True:
                            not_run = [
                                {"source": str(source), "location": location, "observation": "not_run"}
                                for source, _, candidates in active for _, location in candidates
                            ]
                            return type_fault(
                                "mutation_baseline_failed",
                                f"Unchanged source {path} exited {status}. Fix the baseline and rerun.",
                                "server", [], {
                                    "baseline": {"source": str(path), "observation": "undecided",
                                                 "cause": "harness_fault", "exit_status": status, "output": output},
                                    "mutation_caught": 0, "mutation_total": len(not_run), "mutation_not_run": not_run,
                                },
                            )
            baselines.append((baseline, mutants))
        for baseline, mutants in baselines:
            for edit, location in mutants:
                total += 1
                match "completed" in baseline and baseline["completed"]:
                    case False:
                        observation = baseline
                    case _:
                        observation = _launch_bounded_child(edit["source"], bounds, deadline_seconds=_MUTATION_DEADLINE_SECONDS)
                match is_fault(observation):
                    case True:
                        return observation
                match "memory_limit" in observation:
                    case True:
                        undecided.append({"location": location, "memory_limit": observation["memory_limit"]})
                    case _:
                        verdict = classify_mutant_result(
                            baseline["output"], observation["output"], observation["completed"],
                        )
                        caught += _choose(verdict["verdict"] == "caught", 1, 0)
        return caught, total, undecided

    # inherits: hd=python/honest-test/honest-test.hd::_is_vocab -> feature=specs/features/honest-test.feature::_is_vocab recognizes a vocabulary record by its base types -> test=python/honest-test/conformance/probe_run_suite.py::probe_run_suite
    # hd: _is_vocab
    def _is_vocab(accepts):
        return hasattr(accepts, "get") and "base_types" in accepts

    # inherits: hd=python/honest-test/honest-test.hd::_checkable -> feature=specs/features/honest-test.feature::_checkable chooses non-boundary links that accept a vocabulary -> test=python/honest-test/conformance/probe_run_suite.py::probe_run_suite
    # hd: _checkable
    def _checkable(pair):
        return (not pair[1]["boundary"]) and _is_vocab(pair[1]["accepts"])

    # inherits: hd=python/honest-test/honest-test.hd::_link_findings -> feature=specs/features/honest-test.feature::_link_findings runs the link on independent manifests and checks result equality and input mutation -> test=python/honest-test/conformance/probe_run_suite.py::probe_run_suite
    # hd: _link_findings
    def _link_findings(link, accepts):
        findings = []
        for manifest in enumerate_sets(accepts):
            first = invoke_probe(link, copy.deepcopy(manifest))
            second = invoke_probe(link, copy.deepcopy(manifest))
            findings.extend(purity_findings(first, second))
            before = copy.deepcopy(manifest)
            invoke_probe(link, manifest)
            findings.extend(mutation_findings(before, manifest))
        return findings

    # inherits: hd=python/honest-test/honest-test.hd::_honesty_failures -> feature=specs/features/honest-test.feature::_honesty_failures tallies failure findings for checkable links -> test=python/honest-test/conformance/probe_run_suite.py::probe_run_suite
    # hd: _honesty_failures
    def _honesty_failures(live):
        checkable = filter(_checkable, zip(live["links"], live["link_declarations"]))
        findings = [found for link, decl in checkable for found in _link_findings(link, decl["accepts"])]
        return len(list(filter(lambda found: found["kind"] == "failure", findings)))

    # inherits: hd=python/honest-test/honest-test.hd::_contract_failures -> feature=specs/features/honest-test.feature::_contract_failures tallies downstream server rejections for the live chains -> test=python/honest-test/conformance/probe_run_suite.py::probe_run_suite
    # hd: _contract_failures
    def _contract_failures(live):
        checkable = filter(lambda entry: _is_vocab(entry["vocab"]), live["chain_declarations"])
        findings = []
        for entry in checkable:
            links = entry["links"]
            for upstream, downstream in zip(links, links[1:]):
                for case in enumerate_test_cases(entry["vocab"], entry["binding"]):
                    answer = invoke_probe(upstream, case)
                    rejected = _pick(
                        is_fault(answer),
                        lambda: False,
                        lambda: server_rejection(invoke_probe(downstream, answer)),
                    )
                    findings.extend(chain_contract_findings(rejected))
        return len(list(filter(lambda found: found["kind"] == "failure", findings)))

    # inherits: hd=python/honest-test/honest-test.hd::_machine_checks -> feature=specs/features/honest-test.feature::_machine_checks collects valid, invalid and adversarial transition findings -> test=python/honest-test/conformance/probe_run_suite.py::probe_run_suite
    # hd: _machine_checks
    def _machine_checks(machine):
        return test_valid_transitions(machine, transition) + test_invalid_transitions(machine, transition) + test_adversarial_state_machine(machine, transition)

    # inherits: hd=python/honest-test/honest-test.hd::_machine_failures -> feature=specs/features/honest-test.feature::_machine_failures tallies failure findings across live state machines -> test=python/honest-test/conformance/probe_run_suite.py::probe_run_suite
    # hd: _machine_failures
    def _machine_failures(live):
        findings = [found for machine in live["machines"] for found in _machine_checks(machine)]
        return len(list(filter(lambda found: found["kind"] == "failure", findings)))

    # inherits: hd=python/honest-test/honest-test.hd::_machine_adversarial_total -> feature=specs/features/honest-test.feature::_machine_adversarial_total counts the adversarial neighbors generated for states and events -> test=python/honest-test/conformance/probe_run_suite.py::probe_run_suite
    # hd: _machine_adversarial_total
    def _machine_adversarial_total(machine):
        return sum(
            len(set(adversarial_neighbors(name)).difference(members))
            for members in (machine["states"], machine["events"])
            for name in members
        )

    # inherits: hd=python/honest-test/honest-test.hd::_machine_adversarial_failures -> feature=specs/features/honest-test.feature::_machine_adversarial_failures counts unexpected adversarial transition results for one machine -> test=python/honest-test/conformance/probe_run_suite.py::probe_run_suite
    # hd: _machine_adversarial_failures
    def _machine_adversarial_failures(machine):
        return len(list(filter(lambda found: found["kind"] == "failure", test_adversarial_state_machine(machine, transition))))

    # inherits: hd=python/honest-test/honest-test.hd::_adversarial_rejected -> feature=specs/features/honest-test.feature::_adversarial_rejected counts adversarial inputs the live machines rejected -> test=python/honest-test/conformance/probe_run_suite.py::probe_run_suite
    # hd: _adversarial_rejected
    def _adversarial_rejected(live):
        total = sum(_machine_adversarial_total(machine) for machine in live["machines"])
        failures = sum(_machine_adversarial_failures(machine) for machine in live["machines"])
        return total - failures

    # inherits: hd=python/honest-test/honest-test.hd::_warnings -> feature=specs/features/honest-test.feature::_warnings counts warnings from monitored sample manifests -> test=python/honest-test/conformance/probe_run_suite.py::probe_run_suite
    # hd: _warnings
    def _warnings(live):
        checkable = filter(_checkable, zip(live["links"], live["link_declarations"]))
        findings = []
        for link, decl in checkable:
            manifests = list(enumerate_sets(decl["accepts"]))
            io_record = [
                observed
                for manifest in manifests
                for observed in read_monitored_link(io_monitor, link, manifest)
            ]
            call_record = [
                observed
                for manifest in manifests
                for observed in read_monitored_link(call_monitor, link, manifest)
            ]
            findings.extend(
                monitor_findings(link, io_record, "io")
                + monitor_findings(link, call_record, "nondeterminism")
            )
        return len(list(filter(lambda found: found["kind"] == "warning", findings)))

    # inherits: hd=python/honest-test/honest-test.hd::_predicate_findings -> feature=python/honest-test/features/honest-test.feature::_predicate_findings collects predicate generation failures -> test=python/honest-test/conformance/probe_run_suite.py::probe_predicate_generation
    # hd: _predicate_findings
    def _predicate_findings(live):
        source_nodes = {
            path.name: list(filter(lambda node: node.type in ("function_definition", "lambda"), walk(root)))
            for path, root in zip(paths, roots)
        }

        # inherits: hd=python/honest-test/honest-test.hd::_source_node -> feature=python/honest-test/features/honest-test.feature::_source_node matches a predicate by source line and name -> test=python/honest-test/conformance/probe_run_suite.py::probe_predicate_generation
        # hd: _source_node
        def _source_node(fn):
            code = fn.__code__
            candidates = _read_or(source_nodes, Path(code.co_filename).name, ())
            for node in candidates:
                parent = node.parent
                origin = _choose(parent.type == "decorated_definition", parent, node)
                match origin.start_point.row + 1 == code.co_firstlineno:
                    case True:
                        name = node.child_by_field_name("name")
                        match name is None or name.text.decode("utf-8") == code.co_name:
                            case True:
                                return node
            return None

        # inherits: hd=python/honest-test/honest-test.hd::_strategy -> feature=python/honest-test/features/honest-test.feature::_strategy follows a predicate delegate -> test=python/honest-test/conformance/probe_run_suite.py::probe_predicate_generation
        # hd: _strategy
        def _strategy(fn, visited):
            match inspect.isfunction(fn) and fn not in visited:
                case False:
                    return "external_lookup", None
            node = _source_node(fn)
            match node is None:
                case True:
                    return "external_lookup", None
            strategy = classify_predicate(node)
            match strategy:
                case "external_lookup":
                    for call in filter(lambda item: item.type == "call", walk(node)):
                        target = call.child_by_field_name("function")
                        match target.type:
                            case "identifier":
                                callee = fn.__globals__.get(target.text.decode("utf-8"))
                                resolved, body = _strategy(callee, visited | {fn})
                                match resolved != "external_lookup":
                                    case True:
                                        return resolved, body
            return strategy, node

        observations = []
        seen = set()
        vocabularies = live["vocabularies"] + [
            decl["accepts"] for decl in filter(lambda decl: _is_vocab(decl["accepts"]), live["link_declarations"])
        ]
        for vocab in vocabularies:
            for name, recognizer in vocab["base_types"].items():
                match recognizer["kind"]:
                    case "predicate":
                        fn = recognizer["fn"]
                    case _:
                        continue
                identity = (name, id(fn))
                match identity in seen:
                    case True:
                        continue
                seen.add(identity)
                strategy, body = _strategy(fn, set())
                settings = _read_or(supplied, name, {})
                configured = _read_or(settings, "strategy", strategy)
                supplied_inputs = supplied_cases(name, supplied)
                valid, invalid = supplied_inputs["valid"], supplied_inputs["invalid"]
                sampled = []
                supported = True
                match configured:
                    case "fibonacci" | "numeric":
                        floating = _read_or(settings, "float", body is not None and any(map(
                            lambda node: node.type == "float" or node.text == b"float", walk(body),
                        )))
                        scale = _choose(floating, 100, 1)
                        limit = _read_or(settings, "limit", 1_000_000 / scale)
                        scaled_limit = limit * scale
                        match 0 < scaled_limit < math.inf:
                            case True:
                                values = fibonacci_sequence(scaled_limit, _read_or(settings, "negative", True))
                                sampled = [_pick(floating, lambda: str(value / scale), lambda: str(value)) for value in values]
                            case _:
                                observations.append(_finding("failure", "predicate_case_failed", "Use a positive finite Fibonacci limit.", name))
                    case "length_bounded":
                        lengths = enumerate_lengths(body)
                        supported = bool(lengths["valid"] or lengths["invalid"])
                        valid = [*valid, *lengths["valid"]]
                        invalid = [*invalid, *lengths["invalid"]]
                    case "character_class":
                        sampled = ["", "a", "A", "0", "a0", "é", "Ω", "١", "²", "_", " "]
                    case "supplied_only":
                        pass
                    case _:
                        supported = False
                match not supported and supplied_inputs["missing"]:
                    case True:
                        observations.append(_finding("warning", "missing_supplied_values", "Supply valid and invalid inputs in honest-test.toml.", name))
                cases = [(value, True) for value in valid] + [(value, False) for value in invalid]
                for token, expected in cases + [(value, None) for value in sampled]:
                    try:  # honest: ignore HC-P002: invoke the adopter predicate at the case observation boundary
                        answer = invoke_probe(fn, token)
                    except Exception as error:
                        observations.append(_finding("failure", "predicate_case_failed", f"Input {token!r} raised {type(error).__name__}: {error}", name))
                        continue
                    boolean = answer is True or answer is False
                    match not boolean or (expected is not None and answer is not expected):
                        case True:
                            observations.append(_finding("failure", "predicate_case_failed", f"Input {token!r} expected {expected!r}, got {answer!r}.", name))
        return observations

    # inherits: hd=python/honest-test/honest-test.hd::_complete_run -> feature=specs/features/honest-test.feature::_complete_run measures the selected source and renders and records the report when observation is available -> test=python/honest-test/conformance/probe_mutation_memory_cli.py::run
    # hd: _complete_run
    def _complete_run(sources):
        tally = _mutation_tally(sources)
        match is_fault(tally):
            case True:
                return tally
        caught, total, undecided = tally
        stems = _module_stems(_module_files(src_dir))
        modules = _import_modules(src_dir, stems)
        live = _read_declarations(_module_inventory(src_dir, modules))
        permutations = sum(len(enumerate_sets(vocab)) for vocab in live["vocabularies"])
        coverage = build_coverage_report(_vocab_coverage(live), {}, {}, {})
        findings = _predicate_findings(live)
        for path, root in zip(paths, roots):
            findings.extend(_quality_findings(root, path.name, max_lines, max_mocks))
        for chain, entry in zip(live["chains"], live["chain_declarations"]):
            match _is_vocab(entry["vocab"]) and not entry["boundary"]:
                case True:
                    for manifest in enumerate_test_cases(entry["vocab"], entry["binding"]):
                        findings.extend(
                            {**finding, "location": entry["name"]}
                            for finding in run_idempotency_check(chain, manifest)
                        )
        for provider in live["providers"]:
            findings.extend(
                {**finding, "location": provider["name"]}
                for finding in run_auth_honesty_check(provider, auth_context)
            )
        components = live["components"]
        for first, second in combinations(components, 2):
            findings.extend(test_css_isolation(first, second))
        findings.extend(test_route_isolation(components))
        startups = list(filter(lambda component: "startup" in component, components))
        match bool(startups):
            case True:
                findings.extend(run_startup_isolation_check(startups, lambda component: component["startup"](component)))
        report = build_run_report(
            len(live["chains"]), len(live["links"]), len(live["vocabularies"]),
            permutations, _honesty_failures(live) + _contract_failures(live) + _machine_failures(live)
            + sum(item['kind'] == 'failure' for item in findings),
            _adversarial_rejected(live), _warnings(live)
            + sum(item['kind'] == 'warning' for item in findings), coverage, caught, total,
        )
        match bool(undecided):
            case True:
                report["mutation_undecided"] = undecided
        match bool(findings):
            case True:
                report["findings"] = findings
        evidence = _pick(bool(undecided), lambda: f"  mutation undecided: {json.dumps(undecided)}\n", lambda: "")
        details = "".join(
            f"  {finding['code']} ({finding['location']}): {finding['message']}\n"
            for finding in findings
        )
        match scaffolding is not None:
            case True:
                templates = Path(__file__).with_name("step_templates")
                for library in ("honest_protocol_steps", "honest_value_steps"):
                    write_scaffolding(scaffolding / f"{library}.py", read_template(templates / f"{library}.py.txt"))
                for entry in live["chain_declarations"]:
                    module, name = entry["module"], entry["name"]
                    links = [
                        {**link_meta(link), "name": link.__name__}
                        for link in entry["links"]
                    ]
                    generated = generate_scaffolding(f"{module}.{name}", links)
                    write_scaffolding(scaffolding / f"steps_{module}_{name}.py", generated)
        print_report(render_report(report) + evidence + details)
        write_coverage(report)
        return report

    config = read_config(str(Path(src_dir) / "honest-test.toml"))
    limits = _quality_limits(_read_or(config, "rules", {}), 10, 2)
    match limits:
        case {"code": _}:
            return limits
    max_lines, max_mocks = limits
    supplied = resolve_supplied_config(config)
    bdd = _read_or(config, "bdd", None)
    scaffolding = _pick(
        bdd is not None and _read_or(bdd, "auto_generate_scaffolding", True),
        lambda: Path(_read_or(bdd, "scaffolding_dir", "test_scaffolding")),
        lambda: None,
    )
    auth_context = _read_or(_read_or(config, "auth", {}), "context", {})
    runner = _read_or(config, "runner", {})
    match isinstance(runner, dict):
        case False:
            return type_fault("invalid_mutation_bounds", "The runner setting must be a TOML table.", "server", [], {})
    bounds = {key: _read_or(runner, key, default) for key, default in _MUTATION_DEFAULTS.items()}
    invalid_bounds = _validate_mutation_bounds(**bounds)
    match invalid_bounds is not None:
        case True:
            return invalid_bounds
    paths = sorted(Path(src_dir).glob("*.py"))
    texts = [read_source(str(path)) for path in paths]
    roots = [parse_source(text) for text in texts]
    sources_and_mutants = [(text, source_mutants(root, _convert_numbers(_numeric_steps(root)))) for text, root in zip(texts, roots)]
    fault = _first_fault(sources_and_mutants)
    outcomes = _pick(
        fault is not None,
        lambda: [],
        lambda: [
            (text, [apply_verified_mutation(text, index, mutant) for mutant in mutants])
            for (text, mutants), root in zip(sources_and_mutants, roots)
            for index in [build_mutation_span_index(root, text)]
        ],
    )
    files = [{"source": text, "applications": results} for text, results in outcomes]
    plan = plan_mutation_run(files)
    return _pick(
        fault is not None,
        lambda: fault[1],
        lambda: _pick(
            "runnable" in plan,
            lambda: _complete_run([
                (path, entry["source"], list(zip(entry["edits"], (mutant["location"] for mutant in mutants))))
                for path, entry, (_, mutants) in zip(paths, plan["runnable"], sources_and_mutants)
            ]),
            lambda: plan,
        ),
    )


# ---- sinks -----------------------------------------------------------------


# inherits: hd=python/honest-test/honest-test.hd::print_report -> feature=specs/features/honest-test.feature::print_report writes the rendered report text to stdout -> test=python/honest-test/conformance/probe_print_report.py::probe_print_report
# hd: print_report
def print_report(text):
    """Write the already-rendered report text to standard output (section 11)."""
    sys.stdout.write(text)
    return None


# inherits: hd=python/honest-test/honest-test.hd::write_coverage -> feature=specs/features/honest-test.feature::write_coverage writes the report's coverage as coverage.json -> test=python/honest-test/conformance/probe_write_coverage.py::probe_write_coverage
# hd: write_coverage
def write_coverage(report):
    """Write the report's CoverageReport as coverage.json (sections 11, 9.5)."""
    Path("coverage.json").write_text(json.dumps(report["coverage"]), encoding="utf-8")
    return None


# inherits: hd=python/honest-test/honest-test.hd::write_scaffolding -> feature=specs/features/honest-test.feature::write_scaffolding writes one do-not-edit scaffolding file -> test=python/honest-test/conformance/probe_write_scaffolding.py::probe_write_scaffolding
# hd: write_scaffolding
def write_scaffolding(path, source):
    """Write one do-not-edit scaffolding file into the configured scaffolding directory
    (sections 8.2, 10)."""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(source, encoding="utf-8")
    return None


# inherits: hd=python/honest-test/honest-test.hd::emit_proof_event -> feature=specs/features/honest-test.feature::emit_proof_event emits one proof event through the injected observe runtime -> test=python/honest-test/conformance/probe_emit_proof_event.py::probe_emit_proof_event
# hd: emit_proof_event
def emit_proof_event(event, runtime):
    """Emit one hf.proof.checked event through the injected honest-observe runtime (section
    8.5). A pure local run with no runtime wired emits nothing; here a runtime is present."""
    runtime("hf.proof.checked", event)
    return None
