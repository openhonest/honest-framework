# scenario: _run_command verifies a direct exception from a separate initializer
# inherits: hd=python/honest-check/honest-check-command.hd::_run_command -> feature=specs/features/honest-check.feature::_run_command verifies a direct exception from a separate initializer

from contextlib import chdir, redirect_stderr, redirect_stdout
from io import StringIO
from json import JSONDecodeError, loads
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from honest_check import orchestrate
from honest_check.orchestrate import _run_command
from honest_parse import parse


def probe_run_command_separate_initializer() -> list[str]:
    """Report worker arity and verify the exception against original initializer bytes."""
    argv = [
        "worker.py", "--declaration", "demo.hd", "--exports", "external/__init__.py",
        "--rule", "HC-REF005", "--format", "json",
    ]
    arity = {
        "file": "worker.py",
        "line": 1,
        "col": 1,
        "rule": "HC-REF005",
        "severity": "error",
        "message": "'combine' is declared with 1 parameters and defined with 2",
        "context": "def combine(left, right): return left + right",
        "fixable": False,
    }
    missing = {
        "file": "worker.py",
        "line": None,
        "col": None,
        "rule": "HC-REF005",
        "severity": "error",
        "message": "the declaration names DirectError, which the code defines nowhere",
        "context": "",
        "fixable": False,
    }
    cases = [
        ("LF", b'class DirectError(Exception): pass\n__all__ = ["DirectError"]\nraise DirectError()\n', [arity]),
        ("CRLF", b'class DirectError(Exception): pass\r\n__all__ = ["DirectError"]\r\nraise DirectError()\r\n', [arity]),
        ("already parsed CRLF", b'class DirectError(Exception): pass\r\n__all__ = ["DirectError"]\r\nraise DirectError()\r\n', [arity]),
        ("lone CR", b'# comment\rclass DirectError(Exception): pass\r__all__=["DirectError"]\r', [missing, arity]),
    ]
    failures = []
    expected_plan = {"value": "1", "stderr_lines": [], "exceptions": []}
    for label, initializer, expected_diagnostics in cases:
        with TemporaryDirectory() as directory, chdir(directory):
            Path("honest-check.toml").write_bytes(b'[check]\nadoption = "Declared"\n')
            Path("worker.py").write_bytes(b"def combine(left, right): return left + right\n")
            Path("demo.hd").write_bytes(
                b'module demo\n  layer correctness\n'
                b'  fn combine : (left: int) -> int raises DirectError note "Combines values."\n'
            )
            Path("external").mkdir()
            Path("external/__init__.py").write_bytes(initializer)
            command = ["external/__init__.py", *argv] if label == "already parsed CRLF" else argv
            stdout, stderr = StringIO(), StringIO()
            with (
                redirect_stdout(stdout), redirect_stderr(stderr),
                patch.object(orchestrate, "advance_parse", wraps=orchestrate.advance_parse) as parser_progress,
                patch.object(orchestrate, "export_inputs", wraps=orchestrate.export_inputs) as export_evidence,
            ):
                plan = _run_command(argv=command, recipient="direct")
            if label == "already parsed CRLF":
                original = export_evidence.call_args.args[0]
                if original is None or original["source"] != initializer:
                    failures.append("the CLI dropped the exact already parsed initializer")
            if label == "CRLF":
                original_reads = [item.args[2] for item in parser_progress.call_args_list if item.args[1] == initializer]
                if original_reads != ["external/__init__.py"]:
                    failures.append(f"CRLF input used the wrong parser label: {original_reads!r}")
                failure = parse(b"", "unavailable-fixture-grammar")
                normal_reader = orchestrate.read_parsed_tree

                def provider(raw, grammar):
                    return failure if raw == initializer else normal_reader(raw, grammar)

                fault_output = StringIO()
                with (
                    redirect_stdout(fault_output), redirect_stderr(StringIO()),
                    patch.object(orchestrate, "read_parsed_tree", side_effect=provider),
                ):
                    fault_plan = _run_command(argv=argv, recipient="direct")
                if fault_plan["value"]["parse_failure"] is not failure or fault_output.getvalue():
                    failures.append(f"CRLF provider fault was not forwarded unchanged: {fault_plan!r}")

        try:  # honest: ignore HC-P002: capture invalid output at the CLI boundary
            diagnostics = sorted(loads(stdout.getvalue())["diagnostics"], key=lambda item: item["line"] or 0)
        except (JSONDecodeError, TypeError, KeyError):
            failures.append(f"{label} stdout: expected a JSON report with diagnostics, got {stdout.getvalue()!r}")
            continue
        observed = {"plan": plan, "stderr": stderr.getvalue(), "diagnostics": diagnostics}
        expected = {"plan": expected_plan, "stderr": "", "diagnostics": expected_diagnostics}
        for field, value in expected.items():
            if observed[field] != value:  # honest: ignore HC-P001: record a failed comparison
                failures.append(f"{label} {field}: {observed[field]!r}, expected {value!r}")
    return failures
