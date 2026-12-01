# scenario: run_check runs in base mode
# inherits: hd=python/honest-check/honest-check-command.hd::run_check -> feature=specs/features/honest-check.feature::run_check runs in base mode
"""Check the CLI selects each machine-readable legacy report format."""

from contextlib import chdir, redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree.ElementTree import fromstring

from honest_check import run_check


def probe_run_check_legacy_formats():
    """Emit the same fixture finding as a GitHub annotation and a JUnit failure."""
    with TemporaryDirectory() as directory, chdir(directory):
        Path("fixture.py").write_text("def f(x):\n    if x:\n        return 1\n", encoding="utf-8")
        github, junit = StringIO(), StringIO()
        with redirect_stdout(github):
            github_status = run_check(["fixture.py", "--format", "github"])
        with redirect_stdout(junit):
            junit_status = run_check(["fixture.py", "--format", "junit"])

    github_expected = (
        "::notice::honest-check adoption level Declared\n"
        "::error file=fixture.py,line=2,col=5,title=HC-P001::branch not expressed as a dispatch table\n"
    )
    suite = fromstring(junit.getvalue())
    names = [case.attrib["name"] for case in suite.findall("./testsuite/testcase")]
    checks = (
        ("GitHub status", github_status, "1"),
        ("GitHub report", github.getvalue(), github_expected),
        ("JUnit status", junit_status, "1"),
        ("JUnit cases", names, ["HC-P001:2"]),
    )
    return [
        f"{label}: got {actual!r}, expected {expected!r}"
        for label, actual, expected in filter(lambda row: row[1] != row[2], checks)
    ]
