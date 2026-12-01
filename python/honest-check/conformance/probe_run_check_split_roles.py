# scenario: run_check applies declared split roles only to their owned Python definitions in base mode
# inherits: hd=python/honest-check/honest-check-command.hd::run_check -> feature=specs/features/honest-check.feature::run_check applies declared split roles only to their owned Python definitions in base mode
"""Exercise split role ownership in base mode."""

import contextlib
import io
import json
import tempfile
from pathlib import Path

_BOUNDARY = "src/honest_check/boundary.py"
_COLLISION = "src/honest_check/collision.py"
_MAIN_HD = "honest-check.hd"
_COMMAND_HD = "honest-check-command.hd"
_ROW = (
    '[[tool.honest-check.role-owners]]\n'
    'source = "src/honest_check/boundary.py"\n'
    'definition = "read_format_manifest"\n'
    'owner = "honest-check-command.hd::read_format_manifest"\n'
)
_BOUNDARY_SOURCE = (
    b"def read_format_manifest(path):\n"
    b"    try:\n"
    b"        pass\n"
    b"    except ValueError:\n"
    b"        pass\n"
)
_LEGACY = (
    b'module honest-check\n'
    b'  note "Legacy single-declaration fixture."\n'
    b'  inputs = { "file" : "A format manifest." }\n'
    b'  type FormatVocabulary = list<str> note "Format names for the fixture."\n'
    b'  reader fn read_format_manifest : (path: str) -> FormatVocabulary | NOTHING'
    b' side_effect reads "file" note "Read a format manifest."\n'
)
_COMMENT = b"# hd: read_format_manifest\n"
_SAME_NAME = b"def read_format_manifest():\n    try:\n        pass\n    except ValueError:\n        pass\n"
_NESTED = (
    b"\ndef wrapper():\n    def read_format_manifest():\n"
    b"        try:\n            pass\n        except ValueError:\n            pass\n"
)


def _diagnostic(path, line, col):
    return path, line, col, "HC-P002", "error"


def probe_run_check_split_roles() -> list[str]:
    """Check exact findings for every ownership variant."""
    from honest_check import run_check

    package = Path(__file__).resolve().parents[1]
    split = {name: (package / name).read_bytes() for name in (_MAIN_HD, _COMMAND_HD)}
    original = [_diagnostic(_BOUNDARY, 2, 5)]
    cases = [
        ("valid row", split, _ROW, {}, [], "0"),
        ("omitted row", split, "", {}, original, "1"),
        ("wrong definition", split, _ROW.replace(
            'definition = "read_format_manifest"', 'definition = "read_format_manifest_missing"',
        ), {}, original, "1"),
        ("wrong owner", split, _ROW.replace("::read_format_manifest", "::missing"),
         {}, original, "1"),
        ("duplicate row", split, _ROW + _ROW, {}, original, "1"),
        ("source comment", split, "", {
            _BOUNDARY: _COMMENT + _BOUNDARY_SOURCE,
        }, [_diagnostic(_BOUNDARY, 3, 5)], "1"),
        ("other-file collision", split, _ROW, {_COLLISION: _SAME_NAME},
         [_diagnostic(_COLLISION, 2, 5)], "1"),
        ("nested collision", split, _ROW, {_BOUNDARY: _BOUNDARY_SOURCE + _NESTED},
         [_diagnostic(_BOUNDARY, 9, 9)], "1"),
        ("legacy declaration", {_MAIN_HD: _LEGACY}, "", {}, [], "0"),
        ("no declaration", {}, "", {}, original, "1"),
    ]

    failures = []
    for label, declarations, rows, sources, expected, expected_exit in cases:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "honest-check"
            (root / _BOUNDARY).parent.mkdir(parents=True)
            files = {_BOUNDARY: _BOUNDARY_SOURCE, **declarations, **sources}
            for path, content in files.items():
                (root / path).write_bytes(content)
            (root / "pyproject.toml").write_text(
                '[project]\nname = "honest-check"\nversion = "0.0.0"\n\n' + rows,
                encoding="utf-8",
            )
            stdout, stderr = io.StringIO(), io.StringIO()
            argv = ["src", "--format", "json", "--severity", "error", "--rule", "HC-P002"]
            with (
                contextlib.chdir(root),
                contextlib.redirect_stdout(stdout),
                contextlib.redirect_stderr(stderr),
            ):
                exit_code = run_check(argv)

        report = json.loads(stdout.getvalue())
        diagnostics = [
            (item["file"], item["line"], item["col"], item["rule"], item["severity"])
            for item in report["diagnostics"]
        ]
        observations = [
            ("diagnostics", sorted(diagnostics), expected),
            ("summary.errors", report["summary"]["errors"], len(expected)),
            ("exit code", exit_code, expected_exit),
            ("stderr", stderr.getvalue(), ""),
        ]
        failures.extend(
            f"{label}: {field} was {actual!r}, expected {wanted!r}"
            for field, actual, wanted in observations
            if actual != wanted  # honest: ignore HC-P001: report only mismatched observations
        )
    return failures
