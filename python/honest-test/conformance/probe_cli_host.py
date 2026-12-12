# scenario: run_cli reports its returned Fault as an unsuccessful process exit
# inherits: hd=python/honest-test/honest-test.hd::run_cli -> feature=specs/features/honest-test.feature::run_cli reports its returned Fault as an unsuccessful process exit
# scenario: run_cli exits successfully after a completed run
# inherits: hd=python/honest-test/honest-test.hd::run_cli -> feature=specs/features/honest-test.feature::run_cli exits successfully after a completed run
"""Exercise the real honest-test command and its exit status."""

import importlib
import os
import runpy
import subprocess
import sys
import tempfile
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from importlib.metadata import entry_points
from pathlib import Path

TIMEOUT_SECONDS = 60

MALFORMED_SOURCE = "def (:=!! @#$%\n"
VALID_SOURCE = "value = 1\n"

PARSE_PROBLEM = "the module source handed to the mutation engine does not parse"
PARSE_REMEDY = "fix the source so tree-sitter can parse it, then regenerate the mutants"

FAULT_EXIT_STATUS = 2
SUCCESS_EXIT_STATUS = 0


def _run_honest_test(src_dir: Path, work_dir: Path, *, in_process=False) -> subprocess.CompletedProcess:
    if in_process or os.environ.get("HONEST_MUTATION") == "1":
        # The mutation worker installs its source loader in this interpreter.
        # A fresh interpreter would execute the unchanged host file from disk.
        stdout, stderr = StringIO(), StringIO()
        args = [sys.executable, "-m", "honest_test", str(src_dir)]
        original_argv = sys.argv
        original_directory = Path.cwd()
        entry_module = sys.modules.pop("honest_test.__main__", None)
        status = SUCCESS_EXIT_STATUS
        try:
            sys.argv = [str(src_dir), str(src_dir)]
            os.chdir(work_dir)
            with redirect_stdout(stdout), redirect_stderr(stderr):
                runpy.run_module("honest_test", run_name="__main__", alter_sys=True)
        except SystemExit as exit_status:
            status = exit_status.code or SUCCESS_EXIT_STATUS
        finally:
            os.chdir(original_directory)
            sys.argv = original_argv
            if entry_module is not None:
                sys.modules["honest_test.__main__"] = entry_module
        return subprocess.CompletedProcess(args, status, stdout.getvalue(), stderr.getvalue())
    return subprocess.run(
        [sys.executable, "-m", "honest_test", str(src_dir)],
        cwd=work_dir,
        capture_output=True,
        text=True,
        timeout=TIMEOUT_SECONDS,
        check=False,
    )


def _run_against_source(source_text: str, *, in_process=False) -> subprocess.CompletedProcess:
    with tempfile.TemporaryDirectory() as work:
        work_dir = Path(work)
        src_dir = work_dir / "src"
        src_dir.mkdir()
        (src_dir / "target_module.py").write_text(source_text, encoding="utf-8")
        return _run_honest_test(src_dir, work_dir, in_process=in_process)


# hd: python/honest-test/honest-test.hd::run_cli
# Scenario: run_cli reports its returned Fault as an unsuccessful process exit
def probe_fault_exits_unsuccessfully() -> list[str]:
    failures = []
    for in_process in (False, True):
        result = _run_against_source(MALFORMED_SOURCE, in_process=in_process)
        if result.returncode != FAULT_EXIT_STATUS:
            failures.append(
                f"expected exit status {FAULT_EXIT_STATUS}, got {result.returncode}; "
                f"stderr={result.stderr!r}"
            )
        if PARSE_PROBLEM not in result.stderr:
            failures.append(f"stderr lacks the Fault problem; stderr={result.stderr!r}")
        if PARSE_REMEDY not in result.stderr:
            failures.append(f"stderr lacks the Fault remedy; stderr={result.stderr!r}")
    return failures


# hd: python/honest-test/honest-test.hd::run_cli
# Scenario: run_cli exits successfully after a completed run
def probe_completed_run_exits_successfully() -> list[str]:
    failures = []
    for in_process in (False, True):
        result = _run_against_source(VALID_SOURCE, in_process=in_process)
        if result.returncode != SUCCESS_EXIT_STATUS:
            failures.append(
                f"expected exit status {SUCCESS_EXIT_STATUS}, got {result.returncode}; "
                f"stderr={result.stderr!r}"
            )
        if result.stderr != "":
            failures.append(f"expected empty stderr, got {result.stderr!r}")
    return failures


def probe_invalid_source_path_exits_unsuccessfully() -> list[str]:
    failures = []
    with tempfile.TemporaryDirectory() as work:
        root = Path(work)
        file_path = root / "source.py"
        file_path.write_text(VALID_SOURCE, encoding="utf-8")
        for path in (root / "missing", file_path):
            for in_process in (False, True):
                result = _run_honest_test(path, root, in_process=in_process)
                if result.returncode != FAULT_EXIT_STATUS or str(path) not in result.stderr:
                    failures.append(f"invalid input {path}: {result.returncode}, {result.stderr!r}")
                if "Pass an existing source directory" not in result.stderr:
                    failures.append(f"diagnostic lacks path advice: {result.stderr!r}")
                if result.stdout or (root / "coverage.json").exists():
                    failures.append("invalid path must fail before the run emits its report")
    return failures


def probe_host_entries_are_importable() -> list[str]:
    from honest_test import check_test_body

    failures = []
    cwd = Path.cwd()
    with tempfile.TemporaryDirectory() as work, redirect_stdout(StringIO()) as output:
        try:
            os.chdir(work)
            importlib.import_module("honest_test.__main__")
            if output.getvalue() or (Path(work) / "coverage.json").exists():
                failures.append("importing the CLI entry must not run the suite")
        finally:
            os.chdir(cwd)

    (plugin,) = entry_points(group="pytest11", name="honest_test")
    if plugin.load().check_test_body is not check_test_body:
        failures.append("the installed pytest entry must expose the public collection verdict")
    return failures


PROBES = (
    probe_host_entries_are_importable,
    probe_invalid_source_path_exits_unsuccessfully,
    probe_fault_exits_unsuccessfully,
    probe_completed_run_exits_successfully,
)


def run() -> int:
    exit_status = 0
    for probe in PROBES:
        failures = probe()
        if failures:
            exit_status = 1
            for failure in failures:
                print(f"FAIL {probe.__name__}: {failure}", file=sys.stderr)
        else:
            print(f"PASS {probe.__name__}")
    return exit_status


if __name__ == "__main__":
    sys.exit(run())
