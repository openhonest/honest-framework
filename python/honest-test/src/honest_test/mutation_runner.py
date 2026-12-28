"""The mutation subprocess sub-core: bounded child launch, observation and reaping."""

import io
import math
import os
import signal
import subprocess
from honest_type import fault as type_fault, is_fault
from honest_test._util import _choose, _pick, _read_or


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
