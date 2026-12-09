"""Traceability resolves staged ownership independently of working files."""

from pathlib import Path
import subprocess
import sys


GATE = Path(__file__).with_name("traceability_check.py")


def git(repo, *args):
    return subprocess.run(["git", *args], cwd=repo, text=True, capture_output=True, check=True)


def declaration(module, symbol, claim=""):
    header = f"# Ownership: this declaration owns {claim}.\n" if claim else ""
    return f'{header}module {module}\n  fn {symbol} : () -> int note "returns one"\n'


def provenance(owner, symbol):
    return (
        f"# inherits: hd=python/honest-demo/{owner}.hd::{symbol}"
        f" -> feature=specs/features/demo.feature::{symbol} answers"
        f" -> test=python/tests/probe_demo.py::probe_{symbol}\n"
        f"# hd: {symbol}\ndef {symbol}():\n    return 1\n"
    )


def test_index_ownership_controls_traceability(tmp_path):
    git(tmp_path, "init", "-q")
    package = tmp_path / "python/honest-demo"
    source = package / "src/honest_demo"
    source.mkdir(parents=True)
    base = package / "honest-demo.hd"
    sibling = package / "honest-demo-report.hd"
    claim = "python/honest-demo/src/honest_demo/report.py"
    base.write_text(declaration("honest-demo", "base_call"))
    sibling.write_text(declaration("honest-demo-report", "report_call", claim))
    (package / "pyproject.toml").write_text("[project]\nname='honest-demo'\nversion='0'\n")
    (source / "base.py").write_text(provenance("honest-demo", "base_call"))
    report = source / "report.py"
    report.write_text(provenance("honest-demo-report", "report_call"))
    git(tmp_path, "add", ".")

    def check():
        return subprocess.run([sys.executable, str(GATE)], cwd=tmp_path, text=True, capture_output=True)

    assert check().returncode == 0
    report.write_text(provenance("honest-demo", "report_call"))
    assert check().returncode == 0
    git(tmp_path, "add", ".")
    wrong = check()
    assert wrong.returncode == 1
    assert "honest-demo-report.hd::report_call" in wrong.stderr

    report.write_text(provenance("honest-demo-report", "report_call"))
    sibling.write_text(declaration("honest-demo-report", "report_call", "*.py"))
    git(tmp_path, "add", ".")
    assert "malformed Ownership" in check().stderr

    sibling.write_text(declaration("honest-demo-report", "report_call", claim))
    (package / "honest-demo-conflict.hd").write_text(declaration("honest-demo-conflict", "report_call", claim))
    git(tmp_path, "add", ".")
    assert "conflicting declarations" in check().stderr
