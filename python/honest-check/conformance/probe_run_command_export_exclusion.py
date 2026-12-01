# scenario: _run_command skips the separate export input when HC-REF005 is excluded
# inherits: hd=python/honest-check/honest-check-command.hd::_run_command -> feature=specs/features/honest-check.feature::_run_command skips the separate export input when HC-REF005 is excluded

from contextlib import chdir, redirect_stderr, redirect_stdout
from io import StringIO
from json import loads
from pathlib import Path
from sys import addaudithook
from tempfile import TemporaryDirectory
from weakref import ref

from honest_check.orchestrate import _run_command


def probe_run_command_export_exclusion() -> list[str]:
    """Observe export opens alongside the exact report and direct terminal plan."""
    argv = ["worker.py", "--declaration", "demo.hd", "--exports", "exports.py", "--format", "json"]
    invalid = (
        "exports.py", "HC-REF005", "error",
        "the package initializer requires one literal export list in __all__",
    )
    cases = (
        ("selected", ["--rule", "HC-REF005"], (1, "1", [invalid])),
        ("excluded", ["--no-rule", "HC-REF005"], (0, "0", [])),
        ("selected and excluded", ["--rule", "HC-REF005", "--no-rule", "HC-REF005"], (0, "0", [])),
        ("arity only", ["--rule", "HC-R003"], (0, "0", [])),
    )
    failures = []
    with TemporaryDirectory() as directory, chdir(directory):
        Path("honest-check.toml").write_bytes(b'[check]\nadoption = "Declared"\n')
        Path("worker.py").write_bytes(b"def read(): return 1\n")
        Path("demo.hd").write_bytes(
            b'module demo\n  layer correctness\n  fn read : () -> int note "Returns one."\n'
        )
        Path("exports.py").write_bytes(b'__all__ = ["Ghost", 1]\r\n')
        export_paths = ("exports.py", str(Path("exports.py").absolute()), str(Path("exports.py").resolve()))
        opens = []

        def observe(event, args):
            if event == "open" and args[0] in export_paths:  # honest: ignore HC-P001: select the observed file
                opens.append(args[0])

        # Audit hooks live for the interpreter's lifetime. The hook retains only
        # a weak reference so it stops observing when this probe returns.
        observer = ref(observe)

        def audit(event, args):
            callback = observer()
            if callback is not None:  # honest: ignore HC-P001: scope the audit observer
                callback(event, args)

        addaudithook(audit)
        for label, options, (count, code, diagnostics) in cases:
            opens.clear()
            stdout, stderr = StringIO(), StringIO()
            with redirect_stdout(stdout), redirect_stderr(stderr):
                plan = _run_command(argv=[*argv, *options], recipient="direct")
            expected = {
                "opens": count,
                "plan": {"value": code, "stderr_lines": [], "exceptions": []},
                "stderr": "",
                "diagnostics": diagnostics,
            }
            report = loads(stdout.getvalue())
            observed = {
                "opens": len(opens),
                "plan": plan,
                "stderr": stderr.getvalue(),
                "diagnostics": [
                    (item["file"], item["rule"], item["severity"], item["message"])
                    for item in report["diagnostics"]
                ],
            }
            for field, value in expected.items():
                if observed[field] != value:  # honest: ignore HC-P001: record a failed comparison
                    failures.append(f"{label} {field}: {observed[field]!r}, expected {value!r}")
    return failures
