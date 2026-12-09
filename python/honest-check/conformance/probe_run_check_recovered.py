# scenario: run_check reports a recovered syntax error in base mode
# inherits: hd=python/honest-check/honest-check-command.hd::run_check -> feature=specs/features/honest-check.feature::run_check reports a recovered syntax error in base mode
"""Exercise the completed base-mode report from a real recovered Python file."""

from contextlib import chdir, redirect_stderr, redirect_stdout
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from honest_check import run_check

_ARGS = ["broken.py", "--format", "json", "--severity", "error", "--rule", "HC-SYN"]
_CASES = [
    {"label": "gate mode", "argv": _ARGS, "exit_code": "1"},
    {"label": "report mode", "argv": [*_ARGS, "--report"], "exit_code": "0"},
]
_DIAGNOSTICS = [
    {
        "file": "broken.py",
        "line": None,
        "col": None,
        "rule": "HC-SYN",
        "severity": "error",
        "message": "source does not parse",
        "context": "",
        "fixable": False,
    },
]


def probe_run_check_recovered():
    """Require the same single syntax error in both modes and each mode's exit code."""
    failures = []
    for case in _CASES:
        label = case["label"]
        stdout = StringIO()
        stderr = StringIO()
        with TemporaryDirectory() as directory, chdir(directory):
            Path("honest-check.toml").write_bytes(b'[check]\nadoption = "Declared"\n')
            Path("broken.py").write_bytes(b"p = chain(links=[])\nbroken =\n")
            with redirect_stdout(stdout), redirect_stderr(stderr):
                exit_code = run_check(case["argv"].copy())

        observations = [
            ("exit code", exit_code, case["exit_code"]),
            ("stderr", stderr.getvalue(), ""),
        ]
        try:  # honest: ignore HC-P002: decode the CLI output under test
            report = json.loads(stdout.getvalue())
            observations.extend([
                ("diagnostics", json.dumps(report["diagnostics"], sort_keys=True),
                 json.dumps(_DIAGNOSTICS, sort_keys=True)),
                ("summary.errors", json.dumps(report["summary"]["errors"]), "1"),
            ])
        except (ValueError, KeyError, TypeError):
            failures.append(f"{label}: invalid JSON report: {stdout.getvalue()!r}")

        failures.extend(
            f"{label}: {field} was {actual!r}, expected {expected!r}"
            for field, actual, expected in observations
            if actual != expected  # honest: ignore HC-P001: collect only mismatched observations
        )
    return failures
