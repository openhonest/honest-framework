import json
import os
import sys
from contextlib import chdir, redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
from subprocess import run
from tempfile import TemporaryDirectory

from honest_check import run_check
from honest_check.boundary import read_command_config
from honest_check.orchestrate import _run_command


_BRANCH = "def choose(flag):\n    if flag:\n        return 1\n    return 0\n"
_CLEAN = "def clean(value):\n    return value\n"
_CONFIG = '[check]\npaths = ["branch.py"]\nadoption = "Declared"\n[rules]\ndisable = ["HC-P001"]\n'


def _command(args):
    output = StringIO()
    with redirect_stdout(output):
        result = run_check(["--format", "json", *args])
    text = output.getvalue()
    return result, json.loads(text) if text else None


def _findings(report):
    return [(item["rule"], item["severity"]) for item in report["diagnostics"]]


def probe_checker_command_config():
    with TemporaryDirectory() as bare, chdir(bare):
        assert read_command_config("") == {"directory": "", "data": {}}
    with TemporaryDirectory() as directory:
        root = Path(directory).resolve()
        child = root / "child"
        child.mkdir()
        (root / "branch.py").write_text(_BRANCH)
        (child / "clean.py").write_text(_CLEAN)
        (child / "orchestrators.py").write_text(
            "@orchestrator\ndef first():\n    read()\n\n@orchestrator\ndef second():\n    read()\n"
        )
        (root / "honest-check.toml").write_text(_CONFIG)
        (child / "explicit.toml").write_text('[check]\nadoption = "Structural"\n')
        (child / "rule-settings.toml").write_text("[rules.HC-OR003]\nmin_run = 1\n")
        (child / "invalid.toml").write_text("missing_assignment\n")
        (child / "invalid-utf8.toml").write_bytes(b"\xff")
        (child / "paths.toml").write_text('[check]\npaths = [2]\n')
        (child / "rules.toml").write_text('[rules]\ndisable = "HC-P001"\n')
        (child / "empty-rule.toml").write_text('[rules]\ndisable = [""]\n')
        (child / "section.toml").write_text('check = "not a table"\n')
        with chdir(child):
            status, explicit = _command(["--config", "explicit.toml", "clean.py"])
            assert status == "0" and explicit["summary"]["adoption"] == "Structural"
            status, rule_settings = _command(
                ["--config", "rule-settings.toml", "--rule", "HC-OR003", "orchestrators.py"],
            )
            assert status == "0" and _findings(rule_settings) == [("HC-OR003", "warning")]
            status, nearest = _command([])
            assert status == "0" and nearest["summary"]["adoption"] == "Declared"
            assert _findings(nearest) == []
            status, selected = _command(["--rule", "HC-P001"])
            assert status == "1" and _findings(selected) == [("HC-P001", "error")]
            assert selected["diagnostics"][0]["file"] == str(root / "branch.py")
            status, declared = _command(["--rule", "HC-P001", "--no-rule", "HC-P001"])
            assert status == "0" and _findings(declared) == []
            status, positional = _command(["--rule", "HC-P001", "clean.py"])
            assert status == "0" and _findings(positional) == []
            status, report = _command(["--report"])
            assert status == "0" and _findings(report) == [("HC-P001", "error")]
            status, omitted = _command(["--config", "explicit.toml", "--rule", "HC-P001"])
            assert status == "0" and _findings(omitted) == []
            error_stream = StringIO()
            with redirect_stderr(error_stream):
                plan = _run_command(["--config", "missing.toml"], "shell")
            assert len(plan["exceptions"]) == 1 and plan["exceptions"][0].code == 2
            assert error_stream.getvalue() == plan["stderr_lines"][0] + "\n"
            assert error_stream.getvalue().startswith("cannot read honest-check configuration missing.toml:")
            for path, expected in (
                ("missing.toml", "missing.toml"), ("invalid.toml", "invalid.toml"),
                ("invalid-utf8.toml", "invalid-utf8.toml"), (".", "configuration"),
                ("paths.toml", "[check].paths"), ("rules.toml", "[rules].disable"),
                ("section.toml", "[check]"), ("empty-rule.toml", "[rules].disable"),
            ):
                failure, output = _command(["--config", path, "clean.py"])
                assert output is None and expected in failure["problem"], (path, failure, output)
                assert failure["remedy"] == "correct the honest-check.toml settings or supply a valid --config file"
                if os.environ.get("HONEST_MUTATION") != "1":
                    shell = run([sys.executable, "-m", "honest_check.cli", "--config", path, "clean.py"],
                                capture_output=True, text=True, check=False)
                    assert shell.returncode == 2 and not shell.stdout and expected in shell.stderr
    return []
