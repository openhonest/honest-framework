# scenario: entry_point reports declaration admission failure through the shell in either mode
# inherits: hd=python/honest-check/honest-check-command.hd::entry_point -> feature=specs/features/honest-check.feature::entry_point reports declaration admission failure through the shell in either mode

import runpy
import sys
from contextlib import chdir, redirect_stderr, redirect_stdout
from io import StringIO
from itertools import compress
from os import environ
from subprocess import run
from sys import executable
from tempfile import TemporaryDirectory

from honest_check import main, run_check
from honest_check.errors import HonestCheckError


_CASES = (
    ("regular", ["--declaration", "missing declarations/./absent.hd"]),
    ("report", ["--declaration", "missing declarations/./absent.hd", "--report"]),
)
_FAULT = {
    "problem": "the --declaration path missing declarations/./absent.hd names no file",
    "remedy": "correct the --declaration path, or fix the declaration so honest-design can parse it",
}
_MESSAGE = "the --declaration path missing declarations/./absent.hd names no file — correct the --declaration path, or fix the declaration so honest-design can parse it"
_CLI_MODULE = "honest_check.cli"
_SHELL_ENTRIES = (
    ("module", ["-m", "honest_check.cli"]),
    ("console entry", ["-c", "from honest_check.cli import entry_point; raise SystemExit(entry_point())"]),
)


def probe_cli_declaration_exit() -> list[str]:
    """A missing declaration returns its Fault and reaches both shell entries as exit 2."""
    failures = []
    mutation = environ.get("HONEST_MUTATION") == "1"
    # Subprocesses cannot see the mutation runner's in-memory loader.
    shell_entries = () if mutation else _SHELL_ENTRIES  # honest: ignore HC-P001: mutation mode selects in-process observation
    with TemporaryDirectory() as directory, chdir(directory):
        for mode, argv in _CASES:
            check_stdout, check_stderr = StringIO(), StringIO()
            with redirect_stdout(check_stdout), redirect_stderr(check_stderr):
                fault = run_check(argv)

            stdout, stderr = StringIO(), StringIO()
            exception = None
            with redirect_stdout(stdout), redirect_stderr(stderr):
                try:  # honest: ignore HC-P002: the CLI boundary exception is evidence for this probe
                    main(argv)
                except HonestCheckError as error:
                    exception = (
                        error.__class__,
                        str(error),
                        error.args,
                        hasattr(error, "parse_failure"),
                    )

            messages = (
                f"{mode}: run_check returned {fault!r}, expected {_FAULT!r}",
                f"{mode}: run_check wrote to stdout",
                f"{mode}: run_check wrote to stderr",
                f"{mode}: main returned the wrong exception evidence: {exception!r}",
                f"{mode}: main wrote to stdout",
                f"{mode}: main wrote to stderr",
            )
            mismatches = (
                fault != _FAULT,
                check_stdout.getvalue() != "",
                check_stderr.getvalue() != "",
                exception != (HonestCheckError, _MESSAGE, (_MESSAGE,), False),
                stdout.getvalue() != "",
                stderr.getvalue() != "",
            )
            failures.extend(compress(messages, mismatches))

            for entry, command in shell_entries:
                result = run([executable, *command, *argv], capture_output=True, check=False)
                shell_messages = (
                    f"{mode} {entry}: exited {result.returncode}, expected 2",
                    f"{mode} {entry}: shell wrote to stdout",
                    f"{mode} {entry}: shell stderr differed from the exact diagnostic",
                )
                shell_mismatches = (
                    result.returncode != 2,
                    result.stdout != b"",
                    result.stderr != (_MESSAGE + "\n").encode("utf-8"),
                )
                failures.extend(compress(shell_messages, shell_mismatches))
            module_stdout, module_stderr = StringIO(), StringIO()
            exit_observation = None
            saved_argv = sys.argv
            # Let runpy resolve the loader even if an earlier probe imported the CLI.
            cached_cli = sys.modules.pop(_CLI_MODULE, None)
            try:
                sys.argv = ["--declaration", *argv]
                with redirect_stdout(module_stdout), redirect_stderr(module_stderr):
                    try:  # honest: ignore HC-P002: SystemExit is the process boundary evidence
                        runpy.run_module(_CLI_MODULE, run_name="__main__", alter_sys=False)
                    except SystemExit as error:
                        exit_observation = (type(error.code), error.code)  # honest: ignore HC-P005: the exit code type is part of the contract
            finally:
                sys.argv = saved_argv
                if cached_cli is not None:  # honest: ignore HC-P001: restore the module only when it was cached
                    sys.modules[_CLI_MODULE] = cached_cli

            module_messages = (
                f"{mode} in-process module: exit was {exit_observation!r}, expected integer 2",
                f"{mode} in-process module: wrote to stdout",
                f"{mode} in-process module: stderr differed from the exact diagnostic",
            )
            module_mismatches = (
                exit_observation != (int, 2),
                module_stdout.getvalue() != "",
                module_stderr.getvalue() != _MESSAGE + "\n",
            )
            failures.extend(compress(module_messages, module_mismatches))

            if mutation:  # honest: ignore HC-P001: only mutation mode needs a console call in this process
                console_stdout, console_stderr = StringIO(), StringIO()
                console_exit = None
                try:
                    sys.argv = ["honest-check", *argv]
                    with redirect_stdout(console_stdout), redirect_stderr(console_stderr):
                        try:  # honest: ignore HC-P002: distinguish import-time exits from entry_point exits
                            from honest_check.cli import entry_point
                        except SystemExit as error:
                            console_exit = ("during import", error.code)
                        else:
                            try:  # honest: ignore HC-P002: SystemExit is the console boundary evidence
                                entry_point()
                            except SystemExit as error:
                                console_exit = (type(error.code), error.code)  # honest: ignore HC-P005: the exit code type is part of the contract
                finally:
                    sys.argv = saved_argv

                console_messages = (
                    f"{mode} in-process console entry: exit was {console_exit!r}, expected integer 2",
                    f"{mode} in-process console entry: wrote to stdout",
                    f"{mode} in-process console entry: stderr differed from the exact diagnostic",
                )
                console_mismatches = (
                    console_exit != (int, 2),
                    console_stdout.getvalue() != "",
                    console_stderr.getvalue() != _MESSAGE + "\n",
                )
                failures.extend(compress(console_messages, console_mismatches))
    return failures
