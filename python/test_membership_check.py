"""Inert workspace fixtures for HC-REF011 membership discovery."""

from pathlib import Path
import subprocess
import sys


GATE = Path(__file__).with_name("membership-check.py")


def _member(root, name, manifest, declared=False):
    directory = root / name
    directory.mkdir(parents=True)
    (directory / manifest).touch()
    if declared:
        (directory / f"{directory.name}.hd").write_text(f"module {directory.name}\n")


def _run(root):
    return subprocess.run(
        [sys.executable, str(GATE)], cwd=root / "python", text=True, capture_output=True, check=False
    )


def test_membership_keeps_language_paths_distinct(tmp_path):
    _member(tmp_path, "python/same-name", "pyproject.toml", declared=True)
    _member(tmp_path, "javascript/same-name", "package.json")
    _member(tmp_path, "native/missing-rust", "Cargo.toml")
    _member(tmp_path, "native/declared-rust", "Cargo.toml", declared=True)
    _member(tmp_path, "javascript/honest-boot", "package.json")
    (tmp_path / "python/not-a-member").mkdir()

    result = _run(tmp_path)

    assert result.returncode == 1
    assert "javascript/same-name, native/missing-rust" in result.stderr
    for path in ("python/same-name", "native/declared-rust", "honest-boot", "not-a-member"):
        assert path not in result.stderr


def test_membership_passes_declared_or_exempt_members(tmp_path):
    _member(tmp_path, "python/declared", "pyproject.toml", declared=True)
    _member(tmp_path, "javascript/honest-boot", "package.json")
    _member(tmp_path, "rust/declared", "Cargo.toml", declared=True)

    result = _run(tmp_path)

    assert result.returncode == 0
    assert result.stderr == ""
