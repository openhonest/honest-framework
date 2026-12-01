# scenario: entry_point returns exact integer status for completed shell calls
# inherits: hd=python/honest-check/honest-check-command.hd::entry_point -> feature=specs/features/honest-check.feature::entry_point returns exact integer status for completed shell calls

import runpy
import sys
from contextlib import chdir, redirect_stderr, redirect_stdout
from io import StringIO
from json import JSONDecodeError, loads
from os import environ
from pathlib import Path
from subprocess import run
from tempfile import TemporaryDirectory
from tomllib import loads as load_toml

_CASES = (
    ("clean.py", b"def choose(flag):\n    return 1\n", 0, (0, [])),
    ("bad.py", b"def choose(flag):\n    if flag:\n        return 1\n    return 0\n", 1, (1, ["HC-P001"])),
)


def probe_cli_completed_exit() -> list[str]:
    """Completed direct and shell calls report the errors and produce integer status 0 or 1."""
    failures = []
    mutation = environ.get("HONEST_MUTATION") == "1"
    manifest = Path(__file__).resolve().parents[1] / "pyproject.toml"
    binding = load_toml(manifest.read_text(encoding="utf-8"))["project"]["scripts"]["honest-check"]
    module, function = binding.split(":")
    console_source = f"from {module} import {function}\nraise SystemExit({function}())\n"
    for name, source, status, report in _CASES:
        with TemporaryDirectory() as directory, chdir(directory):
            Path(name).write_bytes(source)
            args = ["--format", "json", name]
            console = Path("honest-check")
            console.write_text(console_source, encoding="utf-8")
            stdout, stderr = StringIO(), StringIO()
            saved_argv = sys.argv
            try:
                sys.argv = ["--declaration", *args]
                with redirect_stdout(stdout), redirect_stderr(stderr):
                    phase = "import"
                    try:  # honest: ignore HC-P002: observe the completion contract at the CLI boundary
                        from honest_check.cli import entry_point

                        phase = "call"
                        value = entry_point()
                        direct = ("returned", type(value), value)  # honest: ignore HC-P005: the return type is part of the contract
                    except SystemExit as error:
                        direct = (f"{phase} raised SystemExit", type(error.code), error.code)  # honest: ignore HC-P005: the exit code type is part of the observation
                    except KeyError as error:
                        direct = ("raised KeyError", error.args)
            finally:
                sys.argv = saved_argv

            expected = ("returned", int, status)
            if direct != expected:  # honest: ignore HC-P001: record a failed comparison
                failures.append(f"{name} direct: {direct!r}, expected {expected!r}")
            if stderr.getvalue() != "":  # honest: ignore HC-P001: record a failed comparison
                failures.append(f"{name} direct: stderr was {stderr.getvalue()!r}, expected empty")
            try:  # honest: ignore HC-P002: invalid output is evidence at the CLI boundary
                payload = loads(stdout.getvalue())
                observed = (
                    payload["summary"]["errors"],
                    [item["rule"] for item in payload["diagnostics"] if item["severity"] == "error"],  # honest: ignore HC-P001: select the report errors
                )
            except (JSONDecodeError, KeyError, TypeError) as error:
                observed = (error.__class__.__name__, stdout.getvalue())
            if observed != report:  # honest: ignore HC-P001: record a failed comparison
                failures.append(f"{name} direct: JSON errors were {observed!r}, expected {report!r}")

            for launcher, target, command in (
                ("console", str(console), [str(console)]),
                ("module", module, ["-m", module]),
            ):
                if mutation:  # honest: ignore HC-P001: the mutation loader lives in this process
                    shell_stdout, shell_stderr = StringIO(), StringIO()
                    cached_module = sys.modules.pop(module, None)
                    try:
                        sys.argv = [launcher, *args]
                        with redirect_stdout(shell_stdout), redirect_stderr(shell_stderr):
                            try:  # honest: ignore HC-P002: SystemExit is the shell boundary observation
                                if launcher == "module":  # honest: ignore HC-P001: runpy uses separate module and script launchers
                                    runpy.run_module(target, run_name="__main__", alter_sys=False)
                                else:
                                    runpy.run_path(target, run_name="__main__")
                                actual = ("returned",)
                            except SystemExit as error:
                                actual = ("exited", type(error.code), error.code)  # honest: ignore HC-P005: the exit code type is part of the observation
                            except KeyError as error:
                                actual = ("raised KeyError", error.args)
                    finally:
                        sys.argv = saved_argv
                        if cached_module is not None:  # honest: ignore HC-P001: restore a module only if it was cached
                            sys.modules[module] = cached_module
                else:
                    result = run([sys.executable, *command, *args], capture_output=True, check=False)
                    actual = ("exited", int, result.returncode)
                expected = ("exited", int, status)
                if actual != expected:  # honest: ignore HC-P001: record a failed comparison
                    failures.append(f"{name} {launcher}: {actual!r}, expected {expected!r}")
    return failures
