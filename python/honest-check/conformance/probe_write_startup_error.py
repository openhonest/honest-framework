# scenario: write_startup_error writes a rendered payload and newline
# inherits: hd=python/honest-check/honest-check.hd::write_startup_error -> feature=specs/features/honest-check.feature::write_startup_error writes a rendered payload and newline
"""Observe the startup writer's actual streams and acknowledgement."""

from contextlib import redirect_stderr, redirect_stdout
from io import StringIO

from honest_check.boundary import write_startup_error


_CASES = (
    (
        "broken.py: error HC-SYN: source does not parse",
        "broken.py: error HC-SYN: source does not parse\n",
    ),
    ("", "\n"),
)


def probe_write_startup_error() -> list[str]:
    """Check the exact effects of each independent writer call."""
    failures = []
    for text, expected_stderr in _CASES:
        stdout = StringIO()
        stderr = StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            acknowledged = write_startup_error(text=text)

        actual_stdout = stdout.getvalue()
        actual_stderr = stderr.getvalue()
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
