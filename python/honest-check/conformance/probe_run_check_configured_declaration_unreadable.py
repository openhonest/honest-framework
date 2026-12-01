# scenario: run_check returns a fault when the configured declaration cannot be read
# inherits: hd=python/honest-check/honest-check-command.hd::run_check -> feature=specs/features/honest-check.feature::run_check returns a fault when the configured declaration cannot be read
"""Pin the direct admission fault and both output streams."""

from contextlib import chdir, redirect_stderr, redirect_stdout
from io import StringIO
from itertools import compress
from pathlib import Path
from tempfile import TemporaryDirectory

from honest_check import run_check

_WORKER = b"async def handle():\n    return 1\n\ndef extra():\n    return 2\n\nbroken =\n"
_EXPECTED = (
    {
        "problem": "the --declaration path missing declarations/./absent.hd names no file",
        "remedy": "correct the --declaration path, or fix the declaration so honest-design can parse it",
    },
    "",
    "",
)
_CASES = [
    (["worker.py", "--declaration", "missing declarations/./absent.hd"], _EXPECTED),
    (["worker.py", "--declaration", "missing declarations/./absent.hd", "--report"], _EXPECTED),
]


def probe_run_check_configured_declaration_unreadable():
    """Return the exact fault and leave stdout and stderr empty in both modes."""
    failures = []
    for argv, expected in _CASES:
        stdout = StringIO()
        stderr = StringIO()
        with TemporaryDirectory() as directory, chdir(directory):
            Path("worker.py").write_bytes(_WORKER)
            with redirect_stdout(stdout), redirect_stderr(stderr):
                result = run_check(argv)
        observed = (result, stdout.getvalue(), stderr.getvalue())
        messages = [
            f"run_check({argv!r}) {field}: got {got!r}, expected {want!r}"
            for field, got, want in zip(("return", "stdout", "stderr"), observed, expected)
        ]
        mismatches = [got != want for got, want in zip(observed, expected)]
        failures.extend(compress(messages, mismatches))
    return failures
