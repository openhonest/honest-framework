# scenario: write_cli_error writes one prepared message and one newline
# inherits: hd=python/honest-check/honest-check-command.hd::write_cli_error -> feature=specs/features/honest-check.feature::write_cli_error writes one prepared message and one newline
"""Check the command writer's stdout, stderr, and acknowledgement."""

from contextlib import redirect_stderr, redirect_stdout
from tempfile import TemporaryFile

from honest_check.boundary import write_cli_error


_MESSAGES = (
    "the --declaration path missing declarations/./absent.hd names no file — "
    "correct the --declaration path, or fix the declaration so honest-design can parse it",
    "no grammar named 'zzz'; honest-parse carries css, elixir, go, hd, html, "
    "javascript, jinja, php, python, ruby",
)


def probe_write_cli_error() -> list[str]:
    """Check the observable effects of each direct writer call."""
    failures = []
    for text in _MESSAGES:
        with (
            TemporaryFile(mode="w+", encoding="utf-8", newline="") as stdout,
            TemporaryFile(mode="w+", encoding="utf-8", newline="") as stderr,
        ):
            with redirect_stdout(stdout), redirect_stderr(stderr):
                acknowledged = write_cli_error(text=text)

            stdout.seek(0)
            stderr.seek(0)
            actual_stdout = stdout.read()
            actual_stderr = stderr.read()

        expected_stderr = text + "\n"
        checks = (
            (actual_stdout == "", f"stdout was {actual_stdout!r}, expected ''"),
            (
                actual_stderr == expected_stderr,
                f"stderr was {actual_stderr!r}, expected {expected_stderr!r}",
            ),
            (acknowledged is True, f"returned {acknowledged!r}, expected True"),
        )
        for passed, message in checks:
            if not passed:  # honest: ignore HC-P001: collect each failed observation
                failures.append(f"{text!r}: {message}")
    return failures
