# scenario: run_check reuses an already-parsed context for the export stage
# inherits: hd=python/honest-check/honest-check-command.hd::run_check -> feature=specs/features/honest-check.feature::run_check reuses an already-parsed context for the export stage
"""run_check re-assembles the matching export context for the reuse stage rather than
retaining the prior stage's parsed context, and still reports the correct HC-REF005 outcome."""

import contextlib
import io
import json
import tempfile
from pathlib import Path

_DECLARATION = b'module demo\n\n  layer correctness\n\n  fn read : () -> int note "returns one"\n'
# A package initializer whose one literal __all__ names the declared binding: the valid reuse case.
_VALID = b'def read():\n    return 1\n\n__all__ = ["read"]\n'
# A package initializer whose one literal __all__ names a binding the declaration never names.
_GHOST = b'def read():\n    return 1\n\n__all__ = ["ghost"]\n'
_GHOST_DIAGNOSTIC = {
    "file": "__init__.py",
    "line": None,
    "col": None,
    "rule": "HC-REF005",
    "severity": "error",
    "message": "the declaration names ghost, which the code defines nowhere",
    "context": "",
    "fixable": False,
}

# Each row: files written to the project, the positional discovery order (argv paths), the
# --exports path, and the exact HC-REF005 outcome run_check must report.
_CASES = [
    {
        # The reuse discriminator. __init__.py is both an ordinary positional source and the
        # --exports provider (same absolute path, exact bytes, Python grammar), so the export
        # stage takes the reuse arm. A second ordinary source, other.py, is discovered AFTER
        # __init__.py, so its parsed context is the one left in the prior stage iteration.
        # The reuse arm must re-assemble __init__.py's context (whose literal __all__ is the
        # declared "read") rather than retain other.py's lingering context (whose __all__ is
        # the undeclared "ghost"). Retaining the prior context flips the report to exit "1"
        # with the ghost diagnostic; re-assembling keeps it exit "0" with no diagnostics.
        "label": "reuse re-assembles the matching export context, not the prior stage's",
        "files": [("__init__.py", _VALID), ("other.py", _GHOST)],
        "order": ["__init__.py", "other.py"],
        "exports": "__init__.py",
        "exit_code": "0",
        "diagnostics": [],
    },
    {
        # The faithful single-source scenario fixture: __init__.py is the sole ordinary source
        # and the --exports provider, its literal __all__ names the declared binding, reuse is
        # taken, and the report carries no diagnostics with exit "0".
        "label": "single reused source with a valid export list",
        "files": [("__init__.py", _VALID)],
        "order": ["__init__.py"],
        "exports": "__init__.py",
        "exit_code": "0",
        "diagnostics": [],
    },
    {
        # Non-vacuous positive / boundary control: the same reuse path with an __all__ naming an
        # undeclared binding must produce a concrete HC-REF005 diagnostic and exit "1". This
        # proves the probe asserts real report content rather than passing on an empty report.
        "label": "single reused source with an undeclared export name",
        "files": [("__init__.py", _GHOST)],
        "order": ["__init__.py"],
        "exports": "__init__.py",
        "exit_code": "1",
        "diagnostics": [_GHOST_DIAGNOSTIC],
    },
]


def probe_run_check_reuses_parsed_export_context():
    """The reuse arm re-assembles the matching export context; the HC-REF005 report is correct."""
    from honest_check import run_check

    failures = []
    for case in _CASES:
        stdout = io.StringIO()
        stderr = io.StringIO()
        with tempfile.TemporaryDirectory() as directory, contextlib.chdir(directory):
            Path("demo.hd").write_bytes(_DECLARATION)
            for name, body in case["files"]:
                Path(name).write_bytes(body)
            argv = [
                *case["order"],
                "--declaration", "demo.hd",
                "--exports", case["exports"],
                "--rule", "HC-REF005",
                "--format", "json",
                "--severity", "error",
            ]
            with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
                exit_code = run_check(argv)
        observations = [("exit code", exit_code, case["exit_code"]), ("stderr", stderr.getvalue(), "")]
        try:  # honest: ignore HC-P002: decode the CLI output under test
            report = json.loads(stdout.getvalue())
            observations.append((
                "diagnostics",
                json.dumps(report["diagnostics"], sort_keys=True),
                json.dumps(case["diagnostics"], sort_keys=True),
            ))
        except (ValueError, KeyError, TypeError):
            failures.append(f"{case['label']}: invalid JSON report: {stdout.getvalue()!r}")
        failures.extend(
            f"{case['label']}: {field} was {actual!r}, expected {expected!r}"
            for field, actual, expected in observations
            if actual != expected  # honest: ignore HC-P001: collect only mismatched observations
        )
    return failures
