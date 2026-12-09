# scenario: run_check completes configured declaration crossing
# inherits: hd=python/honest-check/honest-check-command.hd::run_check -> feature=specs/features/honest-check.feature::run_check completes configured declaration crossing
"""run_check crosses configured files and returns the report's exit code."""

import contextlib
import io
import json
import tempfile
from pathlib import Path

_DECLARATION = (
    "module demo\n\n  layer correctness\n\n"
    '  fn handle : () -> int note "returns one synchronously"\n'
)
_SOURCE = "async def handle():\n    return 1\n\ndef extra():\n    return 2\n"
_RECOVERED_SUFFIX = b"\nbroken =\n"
_RECOVERED_DIAGNOSTIC = {
    "file": "worker.py",
    "line": 1,
    "col": 1,
    "rule": "HC-R003",
    "severity": "error",
    "message": "declaration and code disagree about awaiting",
    "context": "async def handle():",
    "fixable": False,
}
_CASES = [
    {
        "rule": "HC-REF005",
        "exports": 'from .worker import handle\n\n__all__ = ["handle"]\n',
        "exit_code": "0",
        "diagnostics": [],
    },
    {
        "rule": "HC-R003",
        "exports": "",
        "exit_code": "1",
        "diagnostics": [("HC-R003", "error", 1)],
    },
    {
        "rule": "HC-REF005",
        "exports": 'from .worker import extra\n\n__all__ = ["extra"]\n',
        "exit_code": "1",
        "diagnostics": [("HC-REF005", "error", 4)],
    },
]


def probe_run_check_configured_crossing():
    """Read the configured declaration and exports, apply the selected rule, and report."""
    from honest_check import run_check

    failures = []
    for case in _CASES:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            declaration = root / "demo.hd"
            declaration.write_text(_DECLARATION)
            (root / "worker.py").write_text(_SOURCE)
            argv = [
                str(root),
                "--declaration", str(declaration),
                "--format", "json",
                "--severity", "error",
                "--rule", case["rule"],
            ]
            if case["exports"]:
                export_file = root / "__init__.py"
                export_file.write_text(case["exports"])
                argv.extend(["--exports", str(export_file)])
            stdout = io.StringIO()
            with contextlib.redirect_stdout(stdout):
                exit_code = run_check(argv)
            if exit_code != case["exit_code"]:
                failures.append(
                    f"run_check with {case['rule']} and exports {case['exports']!r} "
                    f"returned {exit_code!r}, expected {case['exit_code']!r}"
                )
            try:
                report = json.loads(stdout.getvalue())
            except json.JSONDecodeError:
                failures.append(
                    f"run_check with {case['rule']} did not write a JSON report: {stdout.getvalue()!r}"
                )
                continue
            diagnostics = [
                (item["rule"], item["severity"], item["line"])
                for item in report["diagnostics"]
            ]
            if diagnostics != case["diagnostics"]:
                failures.append(
                    f"run_check with {case['rule']} and exports {case['exports']!r} "
                    f"reported {diagnostics!r}, expected {case['diagnostics']!r}"
                )
    return failures + _probe_recovered_crossing(run_check) + _probe_export_variants(run_check)


def _probe_recovered_crossing(run_check):
    failures = []
    for label, flags, expected_exit in [
        ("recovered HC-R003 without --report", [], "1"),
        ("recovered HC-R003 with --report", ["--report"], "0"),
    ]:
        stdout = io.StringIO()
        stderr = io.StringIO()
        with tempfile.TemporaryDirectory() as directory, contextlib.chdir(directory):
            Path("demo.hd").write_bytes(_DECLARATION.encode())
            Path("worker.py").write_bytes(_SOURCE.encode() + _RECOVERED_SUFFIX)
            argv = [
                "worker.py",
                "--declaration", "demo.hd",
                "--format", "json",
                "--severity", "error",
                "--rule", "HC-R003",
                *flags,
            ]
            with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
                exit_code = run_check(argv)
        observations = [
            ("exit code", exit_code, expected_exit),
            ("stderr", stderr.getvalue(), ""),
        ]
        try:  # honest: ignore HC-P002: decode the CLI output under test
            report = json.loads(stdout.getvalue())
            observations.extend([
                ("summary.errors", json.dumps(report["summary"]["errors"]), "1"),
                ("diagnostics", json.dumps(report["diagnostics"], sort_keys=True),
                 json.dumps([_RECOVERED_DIAGNOSTIC], sort_keys=True)),
            ])
        except (ValueError, KeyError, TypeError):
            failures.append(f"{label}: invalid JSON report: {stdout.getvalue()!r}")
        failures.extend(
            f"{label}: {field} was {actual!r}, expected {expected!r}"
            for field, actual, expected in observations
            if actual != expected  # honest: ignore HC-P001: collect only mismatched observations
        )
    return failures


def _probe_export_variants(run_check):
    declaration = b'module demo\n\n  layer correctness\n\n  fn read : () -> int note "returns one"\n'
    literal_lf = b'__all__ = ["read"]\n'
    literal_crlf = b'__all__ = ["read"]\r\n'
    invalid_list = {
        "file": "exports.js",
        "line": None,
        "col": None,
        "rule": "HC-REF005",
        "severity": "error",
        "message": "the package initializer requires one literal export list in __all__",
        "context": "",
        "fixable": False,
    }
    failures = []
    for export_path, positional, source, expected_exit, expected_diagnostics in [
        ("exports.js", ["exports.js"], literal_lf, "0", []),
        ("exports.js", ["exports.js"], b"__all__ = make_exports()\n", "1", [invalid_list]),
        ("exports.js", ["exports.js"], b"__all__ = []\n", "0", []),
        ("exports.js", ["exports.js"], b"", "0", []),
        ("__init__.py", ["__init__.py"], literal_lf, "0", []),
        ("__init__.py", ["__init__.py"], literal_crlf, "0", []),
        ("__init__.py", [], literal_lf, "0", []),
        ("__init__.py", [], literal_crlf, "0", []),
        ("__init__.py", ["__init__.py"], b"# heading\r\n" + literal_crlf, "0", []),
    ]:
        label = f"{export_path}, positional={bool(positional)}, bytes={source!r}"
        stdout = io.StringIO()
        stderr = io.StringIO()
        with tempfile.TemporaryDirectory() as directory, contextlib.chdir(directory):
            Path("demo.hd").write_bytes(declaration)
            Path("worker.py").write_bytes(b"def read():\n    return 1\n")
            Path(export_path).write_bytes(source)
            argv = [
                "worker.py", *positional,
                "--declaration", "demo.hd",
                "--exports", export_path,
                "--rule", "HC-REF005",
                "--format", "json",
            ]
            with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
                exit_code = run_check(argv)
        observations = [
            ("exit code", exit_code, expected_exit),
            ("stderr", stderr.getvalue(), ""),
        ]
        try:  # honest: ignore HC-P002: decode the CLI output under test
            report = json.loads(stdout.getvalue())
            observations.append((
                "diagnostics",
                json.dumps(report["diagnostics"], sort_keys=True),
                json.dumps(expected_diagnostics, sort_keys=True),
            ))
        except (ValueError, KeyError, TypeError):
            failures.append(f"{label}: invalid JSON report: {stdout.getvalue()!r}")
        failures.extend(
            f"{label}: {field} was {actual!r}, expected {expected!r}"
            for field, actual, expected in observations
            if actual != expected  # honest: ignore HC-P001: collect only mismatched observations
        )
    return failures
