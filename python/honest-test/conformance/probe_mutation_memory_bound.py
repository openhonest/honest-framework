"""Exercise the normal subprocess boundary with inert source."""
# inherits: hd=python/honest-test/honest-test.hd::run_mutant_suite -> feature=specs/features/honest-test.feature::run_mutant_suite stops an over-limit process group with observed memory evidence

from contextlib import contextmanager
import json
import os
from pathlib import Path
import shlex
import shutil
import signal
import subprocess
import sys
import time
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

from _cleanup_control import observe_existing_child, reject_cleanup_fault, run_mutant_suite
from honest_test import io_boundary as boundary


def probe_memory_limit():
    memory = (
        "import time\n"
        "data = bytearray(48 * 1024 * 1024)\n"
        "for i in range(0, len(data), 4096): data[i] = 1\n"
        "time.sleep(3)\n"
    )
    wrapper = (
        "import subprocess, sys\n"
        f"child = subprocess.Popen([sys.executable, '-I', '-c', {memory!r}])\n"
        "raise SystemExit(child.wait())\n"
    )
    ceiling = 42 * 1024 * 1024
    started = time.monotonic()
    observation = run_mutant_suite(wrapper, memory_limit_bytes=ceiling, sample_interval_seconds=0.02)
    if time.monotonic() - started >= 2.5:
        return ["the over-limit group must be stopped before its sleeping source can finish"]
    evidence = observation.get("memory_limit", {})
    if (observation.get("completed") is not False or observation.get("output") != ""
            or evidence.get("ceiling_bytes") != ceiling):
        return [f"expected an incomplete memory observation at the configured ceiling, got {observation!r}"]
    if evidence.get("observed_bytes", 0) <= ceiling:
        return [f"observed RSS must exceed the recorded ceiling: {evidence!r}"]
    return []


def probe_capture_and_configuration():
    output = run_mutant_suite(
        "import sys\nsys.stdout.write('a' * 120000)\nsys.stderr.write('b' * 120000)\n",
        capture_limit_bytes=32,
    )
    failures = []
    if output != {"output": "a" * 32 + "b" * 32, "completed": True}:
        failures.append(f"expected both streams to drain with independent byte ceilings: {output!r}")
    for bounds in (
        {"memory_limit_bytes": 0}, {"memory_limit_bytes": True},
        {"sample_interval_seconds": float("nan")}, {"sample_interval_seconds": -1},
        {"capture_limit_bytes": 0},
    ):
        invalid = run_mutant_suite("raise AssertionError('source must not run')", **bounds)
        if invalid.get("code") != "invalid_mutation_bounds":
            failures.append(f"expected explicit invalid bounds fault for {bounds!r}: {invalid!r}")
    return failures


def probe_unavailable_sampler():
    with TemporaryDirectory() as directory:
        marker = Path(directory) / "child-ran"
        source = f"from pathlib import Path; Path({str(marker)!r}).touch()"
        driver = f"import json; from honest_test import run_mutant_suite; print(json.dumps(run_mutant_suite({source!r})))"
        completed = subprocess.run(
            [sys.executable, "-c", driver], capture_output=True, text=True,
            env={**os.environ, "PATH": directory}, timeout=10, check=True,
        )
        result = json.loads(completed.stdout)
        if result.get("code") != "unbounded_child" or marker.exists():
            return [f"sampler failure must precede source execution, got {result!r}"]
    return []


def probe_sampler_scope():
    fault = boundary._unbounded_child("Injected process sampler refusal")
    with (
        patch.object(boundary, "_sample_group_rss", return_value=fault),
        patch.object(boundary, "_start_mutation_child", side_effect=AssertionError("sampler refused launch")) as launch,
    ):
        refused = run_mutant_suite("print('must not start')")
    if refused is not fault or launch.called:
        return [f"a sampler Fault must block launch and propagate unchanged: {refused!r}"]

    with TemporaryDirectory() as directory:
        program = Path(directory) / "ps"
        program.write_text("#!/bin/sh\nexit 0\n")
        program.chmod(0o755)
        state = os.environ.copy()
        try:
            os.environ["PATH"] = directory
            missing_parent = run_mutant_suite("raise AssertionError('must not start')")
            program.write_text(f"#!/bin/sh\nprintf '%s 1\\n' {os.getpgrp()}\n")
            missing_child = run_mutant_suite("from time import sleep; sleep(1)", sample_interval_seconds=0.02)
        finally:
            os.environ.clear()
            os.environ.update(state)
        if missing_parent.get("message") != "No supported sampler can observe this process group.":
            return [f"empty preflight must name the absent process group, got {missing_parent!r}"]
        results = (missing_parent, missing_child)
        if any(result.get("code") != "unbounded_child" for result in results):
            return [f"missing group observations must fail closed, got {results!r}"]
        if "running source group" not in missing_child["message"]:
            return [f"a lost child group must name the failed observation, got {missing_child!r}"]
    child = boundary._start_mutation_child(boundary._child_command(sys.executable, "from time import sleep; sleep(0.25)"))
    with child, _sampler(f"printf '%s 0\\n' {child.pid}"):
        observed = observe_existing_child(
            child, memory_limit_bytes=536870912, capture_limit_bytes=64,
            sample_interval_seconds=0.01, deadline_seconds=2,
        )
    if observed != {"output": "", "completed": True}:
        return [f"a named group with zero RSS is a real sample, got {observed!r}"]
    return []


@contextmanager
def _sampler(program):
    previous = os.environ.copy()
    with TemporaryDirectory() as directory:
        command = Path(directory) / "ps"
        command.write_text("#!/bin/sh\n" + program + "\n")
        command.chmod(0o755)
        try:
            os.environ["PATH"] = directory
            yield
        finally:
            os.environ.clear()
            os.environ.update(previous)


def probe_sampler_errors_and_deadline():
    failures = []
    stalled = "/bin/sleep 0.25"
    with _sampler(stalled):
        timed_out = boundary._sample_group_rss(boundary._sample_steps(None, 0.04))
        preflight = boundary._check_mutation_sampling(timed_out)
    if (timed_out.get("code"), timed_out.get("category")) != ("sample_timeout", "server"):
        failures.append(f"sampler timeout must propagate its server Fault category: {timed_out!r}")
    if (preflight.get("code"), preflight.get("category"), preflight.get("message")) != (
        "unbounded_child", "server", "The process sampler exhausted its deadline."
    ):
        failures.append(f"sampler timeout must explicitly refuse preflight: {preflight!r}")

    # Check fault propagation independently of the operating system's scheduling.
    fault = boundary._unbounded_child("Could not sample process-group memory: inert sampler failure")
    ticks = iter((0.0, 0.005))
    clock = SimpleNamespace(monotonic=lambda: next(ticks))
    child = boundary._start_mutation_child(boundary._child_command(sys.executable, "from signal import pause; pause()"))
    with child:
        with patch.object(boundary, "time", clock), patch.object(boundary, "_sample_group_rss", return_value=fault):
            observed = observe_existing_child(
                child, memory_limit_bytes=536870912, capture_limit_bytes=64,
                sample_interval_seconds=0.005, deadline_seconds=0.5,
            )
    if observed != fault:
        failures.append(f"a failed live sample must return its processing Fault: {observed!r}")

    for program, interval, deadline, expected in (
        (stalled, 0.005, 0.12, {"output": "", "completed": False}),
        ("exit 7", 0.25, 0.07, {"output": "", "completed": False}),
    ):
        with _sampler(program):
            child = boundary._start_mutation_child(boundary._child_command(sys.executable, "from time import sleep; sleep(1)"))
            started = time.monotonic()
            with child:
                observed = observe_existing_child(
                    child, memory_limit_bytes=536870912, capture_limit_bytes=64,
                    sample_interval_seconds=interval, deadline_seconds=deadline,
                )
        if observed != expected or time.monotonic() - started > 0.7:
            failures.append(f"deadline must promptly produce the legacy incomplete observation: {observed!r}")

    with _sampler(f"printf '%s 1024\\n' {os.getpgrp()}; exit 7"):
        nonzero = run_mutant_suite("raise AssertionError('must not spawn')")
    if nonzero.get("code") != "unbounded_child":
        failures.append(f"nonzero sampler exit cannot validate its stdout: {nonzero!r}")

    failed_spawn = run_mutant_suite("invalid\0process argument")
    if (failed_spawn.get("code") != "unbounded_child"
            or not failed_spawn.get("message", "").startswith("Could not start a bounded source process:")):
        failures.append(f"spawn failure must carry its Fault back through the public entry: {failed_spawn!r}")

    with _sampler(f"printf '%s 101\\n%s 17\\n%s 999\\n' 42 42 84"):
        rss = boundary._sample_group_rss(boundary._sample_steps(42, timeout=1))
    if rss != (101 + 17) * 1024:
        failures.append(f"RSS must sum only the requested process group and use KiB: {rss!r}")
    return failures


def probe_deadline_and_group_cleanup():
    failures = []
    child = boundary._start_mutation_child(boundary._child_command(sys.executable, "from time import sleep; sleep(0.4)"))
    with child:
        observed = observe_existing_child(
            child, memory_limit_bytes=536870912, capture_limit_bytes=64,
            sample_interval_seconds=1.0, deadline_seconds=0.0,
        )
        if observed != {"output": "", "completed": False}:
            failures.append(f"an already-expired deadline must return immediately: {observed!r}")

    # This child shares the probe's group and has no separate group named by its PID.
    # The boundary must fall back to killing this single child and reap it.
    with subprocess.Popen([sys.executable, "-I", "-c", "from time import sleep; sleep(0.4)"]) as child:
        reject_cleanup_fault(boundary._stop_mutation_group(child))
        if child.returncode != -signal.SIGKILL:
            failures.append(f"the fallback must kill and reap the child: {child.returncode!r}")
    return failures


def probe_sampling_interval():
    with TemporaryDirectory() as directory:
        log = Path(directory) / "samples"
        ps = shlex.quote(shutil.which("ps"))
        sampler = f"""printf 'x' >> {shlex.quote(str(log))}\nexec {ps} "$@" """
        with _sampler(sampler):
            observation = run_mutant_suite("from time import sleep; sleep(0.55)", sample_interval_seconds=0.15)
        calls = log.read_text(encoding="utf-8")
        if observation != {"output": "", "completed": True} or not 2 <= len(calls) <= 6:
            return [f"sampling must advance after each read at the configured interval: {observation!r}, {len(calls)} calls"]
    return []


def probe_released_bounds():
    expected = {"memory_limit_bytes": 536870912, "sample_interval_seconds": 0.05, "capture_limit_bytes": 1048576}
    failures = []
    if boundary._MUTATION_DEFAULTS != expected or boundary._MUTATION_DEADLINE_SECONDS != 15:
        failures.append(f"released defaults changed: {boundary._MUTATION_DEFAULTS!r}, {boundary._MUTATION_DEADLINE_SECONDS!r}")
    for platform, supported in (("darwin", True), ("linux", True), ("win32", False), ("", False)):
        if boundary._supports_mutation_sampling(platform) is not supported:
            failures.append(f"unexpected sampling capability for {platform!r}")
    unsupported = boundary._check_mutation_sampling(None)
    if (unsupported.get("code"), unsupported.get("message")) != (
        "unbounded_child", "No supported sampler can observe this process group."
    ):
        failures.append(f"unsupported sampler must be refused before launch: {unsupported!r}")
    for resident, expected in ((1023, False), (1024, False), (1025, True)):
        if boundary._memory_ceiling_exceeded(resident, 1024) is not expected:
            failures.append(f"incorrect ceiling decision for {resident} resident bytes")
    for now, cutoff, due in ((1.0, 2.0, False), (2.0, 2.0, True), (3.0, 2.0, True)):
        if boundary._mutation_due(now, cutoff) is not due:
            failures.append(f"deadline and sample become due at the exact cutoff: {now}, {cutoff}")
    if boundary._validate_mutation_bounds(1, 0.001, 1) is not None:
        failures.append("the smallest positive byte limits must remain valid")
    for interval in (0, float("inf")):
        found = boundary._validate_mutation_bounds(1, interval, 1)
        if found != {
            "is_err": True, "code": "invalid_mutation_bounds", "category": "server",
            "message": "Use positive integer byte limits and a positive finite sample interval.",
            "results": [], "detail": {},
        }:
            failures.append(f"non-positive or infinite interval must return the bounds Fault: {found!r}")
    output = run_mutant_suite("import os; os.write(1, b'\\xff')")
    if output != {"output": "\ufffd", "completed": True}:
        failures.append(f"malformed stream bytes must decode with replacement: {output!r}")
    return failures


def run():
    failures = probe_capture_and_configuration() + probe_unavailable_sampler()
    if sys.platform in {"darwin", "linux"}:
        failures += (probe_memory_limit() + probe_sampler_scope() + probe_sampler_errors_and_deadline() + probe_deadline_and_group_cleanup() + probe_sampling_interval()
                     + probe_released_bounds())
    for failure in failures:
        print(f"FAIL mutation memory bound: {failure}")
    return int(bool(failures))


if __name__ == "__main__":
    raise SystemExit(run())
