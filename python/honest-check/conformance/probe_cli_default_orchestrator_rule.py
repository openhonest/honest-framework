# scenario: entry_point enforces the orchestrator rule while dynamic dispatch remains preview
# inherits: hd=python/honest-check/honest-check-command.hd::entry_point -> feature=python/honest-check/features/honest-check.feature::entry_point enforces the orchestrator rule while dynamic dispatch remains preview

from contextlib import chdir, redirect_stdout
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from honest_check.cli import entry_point


def probe_cli_default_orchestrator_rule():
    failures = []
    with TemporaryDirectory() as directory, chdir(directory):
        Path("sample.py").write_text(
            "@orchestrator\n"
            "def first():\n"
            "    return second()\n\n"
            "@orchestrator\n"
            "def second():\n"
            "    return 1\n",
            encoding="utf-8",
        )
        Path("preview.py").write_text("def evaluate(source):\n    return eval(source)\n", encoding="utf-8")
        for source, options, expected in (
            ("sample.py", [], (1, ["HC-OR001"])),
            ("sample.py", ["--rule", "HC-OR001"], (1, ["HC-OR001"])),
            ("sample.py", ["--no-rule", "HC-OR001"], (0, [])),
            ("preview.py", [], (0, [])),
            ("preview.py", ["--rule", "HC-P018"], (1, ["HC-P018"])),
        ):
            output = StringIO()
            with patch("sys.argv", ["honest-check", "--format", "json", *options, source]), redirect_stdout(output):
                status = entry_point()
            findings = json.loads(output.getvalue())["diagnostics"]
            actual = (status, [finding["rule"] for finding in findings])
            if actual != expected:
                failures.append(f"{source} {options or ['default']}: got {actual!r}, expected {expected!r}")
    return failures
