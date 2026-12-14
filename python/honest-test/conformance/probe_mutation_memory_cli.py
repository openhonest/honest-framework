"""Use the normal CLI and library entry points to check config and failure evidence."""

from contextlib import chdir, redirect_stderr, redirect_stdout
import io
import json
import os
from pathlib import Path
import runpy
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

from honest_test import io_boundary
from _cleanup_control import run_suite

_HEAVY = (
    'if __name__ == "__main__":\n'
    '    import time\n'
    '    data = bytearray(48 * 1024 * 1024)\n'
    '    for i in range(0, len(data), 4096): data[i] = 1\n'
    '    time.sleep(1)\n'
)


def _cli(root):
    output, errors = io.StringIO(), io.StringIO()
    original = sys.argv
    sys.argv = ["honest_test", str(root), str(root / "unused")]
    status = 0
    try:
        with TemporaryDirectory() as working, chdir(working), redirect_stdout(output), redirect_stderr(errors):
            runpy.run_module("honest_test", run_name="__main__", alter_sys=True)
    except SystemExit as error:
        status = error.code
    finally:
        sys.argv = original
    return status, output.getvalue(), errors.getvalue()


def probe_mutation_memory_cli():
    with TemporaryDirectory() as directory:
        root = Path(directory)
        config = root / "honest-test.toml"
        config.write_text("[runner]\nmemory_limit_bytes = 31457280\nsample_interval_seconds = 0.02\n")
        (root / "resident.py").write_text(_HEAVY)
        status, output, errors = _cli(root)
        prefix = "  mutation undecided: "
        evidence = [json.loads(line.removeprefix(prefix)) for line in output.splitlines() if line.startswith(prefix)]
        if status != 1 or not evidence or not evidence[0]:
            return [f"expected undecided CLI report and exit 1: {status}, {output!r}, {errors!r}"]
        if any("location" not in row or row["memory_limit"]["ceiling_bytes"] != 31457280 for row in evidence[0]):
            return [f"CLI did not apply the TOML ceiling: {evidence!r}"]
        if "mutation caught:       0 /" not in output:
            return [f"an incomplete baseline cannot give caught credit: {output!r}"]
        config.write_text("[runner]\nmemory_limit_bytes = 0\n")
        status, _, errors = _cli(root)
        if status != 1 or "invalid_mutation_bounds" not in errors:
            return [f"invalid byte limit must produce a CLI fault and exit 1, got {status}, {errors!r}"]
        config.write_text("runner = false\n")
        result = run_suite(str(root))
        if (result.get("code"), result.get("category"), result.get("message")) != (
            "invalid_mutation_bounds", "server", "The runner setting must be a TOML table."
        ):
            return [f"non-table runner must return a configuration fault, got {result!r}"]
    return []


def probe_unavailable_sampling_in_suite():
    with TemporaryDirectory() as directory:
        root = Path(directory)
        fixture = root / "fixture.py"
        executed = root / "source-ran"
        fixture.write_text(f"counter = 123\nopen({str(executed)!r}, 'w').close()\n", encoding="utf-8")
        settings = os.environ.copy()
        try:
            os.environ["PATH"] = directory
            result = run_suite(directory)
            fixture.write_text("pass\n")
            without_mutants = run_suite(directory)
        finally:
            os.environ.clear()
            os.environ.update(settings)
        if result.get("code") != "unbounded_child":
            return [f"the normal suite must surface unavailable sampling, got {result!r}"]
        if executed.exists():
            return ["a refused sampler preflight must precede source execution and import"]
        if without_mutants.get("mutation_total") != 0:
            return [f"a source with no mutants must finish without a sampler, got {without_mutants!r}"]
    return []


def probe_failed_source_sample_in_suite():
    with TemporaryDirectory() as directory:
        root = Path(directory)
        source = root / "src"
        source.mkdir()
        (source / "honest-test.toml").write_text("[runner]\nsample_interval_seconds = 0.2\n")
        sampler = root / "ps"
        sampler.write_text(
            "#!/bin/sh\n"
            f"if test -f '{root / 'preflight'}'; then exit 7; fi\n"
            f": > '{root / 'preflight'}'\n"
            f"printf '%s 1\\n' {os.getpgrp()}\n"
        )
        sampler.chmod(0o755)
        settings = os.environ.copy()
        try:
            os.environ["PATH"] = directory
            for count, phase in ((1, "baseline"), (2, "candidate")):
                (root / "preflight").unlink(missing_ok=True)
                (source / "fixture.py").write_text(
                    'counter = 1\n'
                    f'if __name__ == "__main__" and counter == {count}:\n'
                    '    from time import sleep\n'
                    '    sleep(1)\n'
                )
                with chdir(root):
                    result = run_suite(str(source))
                if (result.get("code") != "unbounded_child"
                        or not result.get("message", "").startswith("Could not sample process-group memory:")):
                    return [f"a failed {phase} sample must be exposed, got {result!r}"]
        finally:
            os.environ.clear()
            os.environ.update(settings)
    return []


def probe_memory_limit_after_completed_baseline():
    with TemporaryDirectory() as directory:
        root = Path(directory)
        (root / "honest-test.toml").write_text(
            "[runner]\nmemory_limit_bytes = 31457280\nsample_interval_seconds = 0.02\n"
        )
        (root / "fixture.py").write_text(
            'counter = 1\n'
            'if counter == 2:\n'
            '    import time\n'
            '    data = bytearray(48 * 1024 * 1024)\n'
            '    for i in range(0, len(data), 4096): data[i] = 1\n'
            '    time.sleep(0.15)\n'
        )
        with chdir(root), redirect_stdout(io.StringIO()):
            result = run_suite(directory)
        if not result.get("mutation_undecided") or result["mutation_total"] <= len(result["mutation_undecided"]):
            return [f"a passing baseline must lead to both ordinary and memory-limited observations: {result!r}"]
    return []


def probe_failed_baseline_preflight():
    with TemporaryDirectory() as directory:
        root = Path(directory)
        marker = root / "candidate-or-import-ran"
        (root / "a_first.py").write_text(
            f'count = 1\nif count != 1 or __name__ != "__main__":\n'
            f'    open({str(marker)!r}, "w").close()\n'
        )
        (root / "b_failed.py").write_text(
            'count = 1\nif __name__ == "__main__":\n    print(count)\n    raise SystemExit(7)\n'
        )
        with chdir(root), redirect_stdout(io.StringIO()) as output:
            report = run_suite(directory)
        status, stdout, stderr = _cli(root)
        failures = []
        detail = report.get("detail", {})
        baseline = detail.get("baseline", {})
        if (report.get("code"), report.get("category"), baseline.get("source"),
                baseline.get("observation"), baseline.get("cause"),
                baseline.get("exit_status"), baseline.get("output")) != (
                    "mutation_baseline_failed", "server", str(root / "b_failed.py"),
                    "undecided", "harness_fault", 7, "1\n"):
            failures.append(f"unchanged exit 7 failed to produce baseline evidence: {report!r}")
        inventory = detail.get("mutation_not_run", [])
        expected_message = f"Unchanged source {root / 'b_failed.py'} exited 7. Fix the baseline and rerun."
        if report.get("message") != expected_message:
            failures.append(f"unchanged baseline failed without repair advice: {report!r}")
        if (detail.get("mutation_caught") != 0 or not inventory
                or len(inventory) != detail.get("mutation_total")
                or {row["observation"] for row in inventory} != {"not_run"}
                or any(not row.get("location") for row in inventory)
                or {Path(row["source"]).name for row in inventory} != {"a_first.py", "b_failed.py"}):
            failures.append(f"unstarted inventory lost or credited: {detail!r}")
        if marker.exists() or (root / "coverage.json").exists() or output.getvalue():
            failures.append("a failed preflight must not run candidates, import modules or publish coverage")
        if (status != 1 or stdout or "mutation_baseline_failed" not in stderr
                or '"exit_status": 7' not in stderr or '"observation": "not_run"' not in stderr):
            failures.append(f"CLI failed to report preflight failure: {status}, {stdout!r}, {stderr!r}")
        return failures


def probe_baseline_launch_fault():
    fault = io_boundary._unbounded_child("Injected unchanged-source launch refusal")
    with TemporaryDirectory() as directory:
        root = Path(directory)
        first_source = "print(0)\n"
        (root / "a_first.py").write_text(first_source, encoding="utf-8")
        (root / "b_later.py").write_text("print(1)\n", encoding="utf-8")
        with (
            chdir(root),
            redirect_stdout(io.StringIO()) as output,
            patch.object(io_boundary, "_sample_group_rss", return_value=1),
            patch.object(io_boundary, "_start_mutation_child", return_value=fault) as launch,
        ):
            report = run_suite(directory)
        started = [call.args[0] for call in launch.call_args_list]
        if report is not fault or started != [[sys.executable, "-I", "-c", first_source]] or output.getvalue() or (root / "coverage.json").exists():
            return [f"an unchanged-source launch Fault must stop the suite and propagate unchanged: {report!r}"]
    return []


def probe_preflight_sampler_fault():
    fault = io_boundary._unbounded_child("Injected suite sampler refusal")
    with TemporaryDirectory() as directory:
        root = Path(directory)
        (root / "baseline.py").write_text("print(0)\n", encoding="utf-8")
        with (
            chdir(root),
            redirect_stdout(io.StringIO()) as output,
            patch.object(io_boundary, "_sample_group_rss", return_value=fault),
            patch.object(io_boundary, "_start_mutation_child", side_effect=AssertionError("preflight refused launch")) as launch,
        ):
            report = run_suite(directory)
        if report is not fault or launch.called or output.getvalue() or (root / "coverage.json").exists():
            return [f"the sampler Fault must abort suite preflight before any launch: {report!r}"]
    return []


def run():
    failures = probe_unavailable_sampling_in_suite()
    if sys.platform in {"darwin", "linux"}:
        failures += (probe_mutation_memory_cli() + probe_failed_source_sample_in_suite()
                     + probe_memory_limit_after_completed_baseline() + probe_failed_baseline_preflight()
                     + probe_baseline_launch_fault() + probe_preflight_sampler_fault())
    for failure in failures:
        print(f"FAIL mutation memory CLI: {failure}")
    return int(bool(failures))
