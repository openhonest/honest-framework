# scenario: main returns zero when report mode completes with errors
# inherits: hd=python/honest-check/honest-check-command.hd::main -> feature=specs/features/honest-check.feature::main returns zero when report mode completes with errors
"""Check the stdout report and returned exit code for a surviving error."""

from contextlib import chdir, redirect_stdout
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from honest_check import main


_CASES = [
    {
        "files": {
            "sample.py": "def choose(flag):\n    if flag:\n        return 1\n    return 0\n",
            "honest-check.toml": '[check]\nadoption = "Declared"\n',
        },
        "argv": ["sample.py", "--report", "--format", "json", "--severity", "error", "--rule", "HC-P001"],
        "exit_code": "0",
        "errors": 1,
    },
]


def probe_cli_report_findings():
    """Return failures when report mode loses the error report or returns a gate failure."""
    failures = []
    for case in _CASES:
        stdout = StringIO()
        with TemporaryDirectory() as directory, chdir(directory):
            for name, contents in case["files"].items():
                Path(name).write_text(contents, encoding="utf-8")
            with redirect_stdout(stdout):
                exit_code = main(case["argv"].copy())
        try:  # honest: ignore HC-P002: stdout is the CLI boundary under test
            errors = json.loads(stdout.getvalue())["summary"]["errors"]
        except (ValueError, KeyError, TypeError):
            errors = None
        observations = [
            ("report mode returned", exit_code, case["exit_code"]),
            ("report mode stdout error count was", errors, case["errors"]),
        ]
        failures.extend(
            f"{label} {actual!r}, expected {expected!r}"
            for label, actual, expected in observations
            if actual != expected  # honest: ignore HC-P001: collect only mismatched observations
        )
    return failures
