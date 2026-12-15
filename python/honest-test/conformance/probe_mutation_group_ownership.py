# scenario: _mutation_child_exited observes death without reaping the group leader
# inherits: hd=python/honest-test/honest-test.hd::_mutation_child_exited -> feature=specs/features/honest-test.feature::_mutation_child_exited observes death without reaping the group leader
# inherits: hd=python/honest-test/honest-test.hd::_stop_mutation_group -> feature=specs/features/honest-test.feature::_stop_mutation_group reports a refused signal for an owned group
import os
import sys
import signal
from subprocess import TimeoutExpired
from types import SimpleNamespace
from unittest.mock import patch

from _cleanup_control import observe_existing_child
from honest_test import io_boundary


def probe_group_ownership():
    child = io_boundary._start_mutation_child(io_boundary._child_command(sys.executable, "print('retained output')"))
    with child:
        os.waitid(os.P_PID, child.pid, os.WEXITED | os.WNOWAIT)
        assert io_boundary._mutation_child_exited(child, io_boundary._wait_flags())
        assert io_boundary._mutation_child_exited(child, io_boundary._wait_flags())
        assert child.returncode is None
        with patch.object(io_boundary.os, "killpg", side_effect=ProcessLookupError):
            observed = observe_existing_child(
                child, memory_limit_bytes=536870912, capture_limit_bytes=64,
                sample_interval_seconds=1, deadline_seconds=1,
            )
        assert observed == {"output": "retained output\n", "completed": True}
        assert child.returncode == 0


def probe_refused_group_signal():
    for error in (PermissionError(1, "injected refusal"), OSError(22, "injected stop error")):
        child = io_boundary._start_mutation_child(io_boundary._child_command(sys.executable, "from time import sleep; sleep(1)"))
        with child:
            try:
                with patch.object(io_boundary.os, "killpg", side_effect=error) as signal_group:
                    with patch.object(io_boundary.subprocess, "run") as read_table:
                        refusal = io_boundary._stop_mutation_group(child)
                read_table.assert_not_called()
                signal_group.assert_called_once_with(child.pid, signal.SIGKILL)
                assert refusal["code"] == "mutation_cleanup_failed"
                assert refusal["category"] == "server"
                assert child.returncode == -signal.SIGKILL
            finally:
                # The test owns this child independently of the group signal.
                if child.returncode is None:
                    child.kill()


def probe_quiescent_group():
    for status, expected in (("Z+", True), ("S", False), (None, False), ("malformed", False), ("timeout", False)):
        child = io_boundary._start_mutation_child(io_boundary._child_command(sys.executable, "pass"))
        with child:
            os.waitid(os.P_PID, child.pid, os.WEXITED | os.WNOWAIT)
            table = "" if status is None else f"{child.pid} {child.pid} Z\n43 {child.pid} {status}\n"
            if status == "malformed":
                table = "not a row"
            timeout = TimeoutExpired("ps", 1) if status == "timeout" else None
            with patch.object(io_boundary.os, "killpg", side_effect=PermissionError(1, "injected refusal")):
                with patch.object(io_boundary.subprocess, "run", return_value=SimpleNamespace(stdout=table), side_effect=timeout) as read_table:
                    result = io_boundary._stop_mutation_group(child)
            read_table.assert_called_once_with(
                ["/bin/ps", "-axo", "pid=,pgid=,stat="],
                capture_output=True, text=True, check=True, timeout=1,
            )
            assert (result is None) is expected
            if status in ("malformed", "timeout"):
                assert "process table:" in result["message"]
            assert child.returncode == 0


def probe_reaped_child():
    child = io_boundary._start_mutation_child(io_boundary._child_command(sys.executable, "pass"))
    with child:
        child.wait()
        with patch.object(io_boundary.os, "killpg") as signal_group:
            refusal = io_boundary._stop_mutation_group(child)
        signal_group.assert_not_called()
        assert refusal["code"] == "mutation_cleanup_failed"


def probe_direct_stop_refusal():
    child = io_boundary._start_mutation_child(io_boundary._child_command(sys.executable, "from time import sleep; sleep(1)"))
    with child:
        try:
            with patch.object(io_boundary.os, "killpg", side_effect=PermissionError(1, "group denied")):
                with patch.object(child, "kill", side_effect=PermissionError(1, "child denied")):
                    result = io_boundary._stop_mutation_group(child)
            assert result["code"] == "mutation_cleanup_failed"
            assert "group denied" in result["message"] and "child denied" in result["message"]
            assert child.returncode is None
        finally:
            child.kill()


def probe_fault_precedes_completion():
    start = io_boundary._start_mutation_child
    children = []

    def track(source):
        child = start(source)
        children.append(child)
        return child

    def apparent_observation(**bounds):
        yield from ()
        return {"output": "apparent result", "completed": True}

    with patch.object(io_boundary, "_start_mutation_child", side_effect=track):
        with patch.object(io_boundary.os, "killpg", side_effect=PermissionError(1, "group denied")):
            with patch.object(io_boundary, "_observe_mutation_child", side_effect=apparent_observation):
                result = io_boundary.run_mutant_suite("from time import sleep; sleep(1)")
    child, = children
    assert result["code"] == "mutation_cleanup_failed"
    assert child.returncode == -signal.SIGKILL
    assert child.stdout.closed and child.stderr.closed


def probe_lost_leader():
    steps = io_boundary._cleanup_steps(42)
    assert next(steps) == ("observe", os.WEXITED | os.WNOHANG | os.WNOWAIT)
    assert steps.send(None) == "signal"
    assert steps.send(PermissionError("refused")) == ("observe", os.WEXITED | os.WNOHANG | os.WNOWAIT)
    final, fault = steps.send(ChildProcessError("gone"))
    assert final is None
    assert fault["message"] == "Could not stop the bounded source group: refused; child cleanup: gone"


def probe_missing_group_fallback():
    # Exercise both halves of the fallback before any probe owns a real child.
    steps = io_boundary._cleanup_steps(42)
    assert next(steps) == ("observe", os.WEXITED | os.WNOHANG | os.WNOWAIT)
    assert steps.send(None) == "signal"
    assert steps.send(ProcessLookupError()) == "kill"
    assert steps.send(None) == "wait"
    assert steps.send(0) == (None, None)

    calls = []
    child = SimpleNamespace(kill=lambda: calls.append("kill"), wait=lambda: calls.append("wait"))

    def child_only():
        yield "kill"
        yield "wait"
        yield None, None

    assert io_boundary._reap_group(child, child_only()) is None
    assert calls == ["kill", "wait"]


def run():
    probe_missing_group_fallback()
    probe_lost_leader()
    probe_quiescent_group()
    probe_reaped_child()
    probe_group_ownership()
    probe_refused_group_signal()
    probe_direct_stop_refusal()
    probe_fault_precedes_completion()
    return 0
