# scenario: discover_declaration keeps split package inputs for definition resolution
# inherits: hd=python/honest-check/honest-check-command.hd::discover_declaration -> feature=specs/features/honest-check.feature::discover_declaration keeps split package inputs for definition resolution
from itertools import compress
from pathlib import Path
from tempfile import TemporaryDirectory

from honest_check.boundary import discover_declaration
from honest_design import read_hd

_SOURCE = "src/honest_check/boundary.py"
_SOURCE_BYTES = b"def read_format_manifest(path):\n    try:\n        pass\n    except ValueError:\n        pass\n"
_PRIMARY = "honest-check.hd"
_COMMAND = "honest-check-command.hd"
_PROJECT = "pyproject.toml"
_LEGACY = """module honest-check
  note "Legacy single-declaration fixture."
  inputs = { "file" : "A format manifest." }
  type FormatVocabulary = list<str> note "Format names for the fixture."
  reader fn read_format_manifest : (path: str) -> FormatVocabulary | NOTHING side_effect reads "file" note "Read a format manifest."
"""
_BINDING = {
    "source": _SOURCE,
    "definition": "read_format_manifest",
    "owner": "honest-check-command.hd::read_format_manifest",
}
_ROW = """[[tool.honest-check.role-owners]]
source = "src/honest_check/boundary.py"
definition = "read_format_manifest"
owner = "honest-check-command.hd::read_format_manifest"
"""
_LITERAL_SOURCE = "src/boundary.py"
_LITERAL_SOURCE_BYTES = b"def read():\n    try:\n        pass\n    except ValueError:\n        pass\n"
_LITERAL_PRIMARY = "module honest-check\n  layer correctness\n"
_LITERAL_COMMAND = """module honest-check-command
  layer correctness
  inputs = { "file" : "fixture" }
  reader fn read : () -> int side_effect reads "file" note "Read the fixture."
"""
_LITERAL_ROW = """[[tool.honest-check.role-owners]]
source = "src/boundary.py"
definition = "read"
owner = "honest-check-command.hd::read"
"""


def probe_discover_declaration() -> list[str]:
    """Discovery supplies exact package-local evidence and preserves legacy discovery."""
    package = Path(__file__).resolve().parents[1]
    primary_text = (package / _PRIMARY).read_text(encoding="utf-8")
    command_text = (package / _COMMAND).read_text(encoding="utf-8")
    primary, = read_hd(primary_text)["ok"]["modules"]
    command, = read_hd(command_text)["ok"]["modules"]
    legacy, = read_hd(_LEGACY)["ok"]["modules"]
    both = {_PRIMARY: primary_text, _COMMAND: command_text}
    owner_metadata = {"tool": {"honest-check": {"role-owners": [_BINDING]}}}
    duplicates = {"tool": {"honest-check": {"role-owners": [_BINDING, _BINDING]}}}
    split = {
        "source_path": _SOURCE,
        "primary": primary,
        "siblings": {_COMMAND: command},
        "metadata": {},
    }
    invalid_hd = "module {"
    metadata_decoys = {"../pyproject.toml": _ROW, "src/honest_check/pyproject.toml": _ROW}
    cases = (
        ("duplicate owner rows", {**both, _PROJECT: _ROW * 2, **metadata_decoys}, {},
         {**split, "metadata": duplicates}),
        ("missing package metadata", {**both, **metadata_decoys}, {}, split),
        ("invalid package metadata", {**both, _PROJECT: "["}, {}, split),
        ("unreadable package metadata", {**both, f"{_PROJECT}/entry": _ROW}, {}, split),
        ("symlinked package metadata", {**both, "../pyproject.toml": _ROW},
         {_PROJECT: "../pyproject.toml"}, split),
        ("invalid primary in split package", {**both, _PRIMARY: invalid_hd, _PROJECT: _ROW}, {},
         {**split, "primary": None, "metadata": owner_metadata}),
        ("invalid sibling HD", {**both, _COMMAND: invalid_hd, _PROJECT: _ROW}, {},
         {**split, "siblings": {}, "metadata": owner_metadata}),
        ("sibling module name mismatch", {**both, _COMMAND: primary_text, _PROJECT: _ROW}, {},
         {**split, "siblings": {}, "metadata": owner_metadata}),
        ("multiple sibling modules", {**both, _COMMAND: command_text + "\n" + primary_text}, {},
         {**split, "siblings": {}}),
        ("symlinked sibling HD", {_PRIMARY: primary_text, f"../{_COMMAND}": command_text},
         {_COMMAND: f"../{_COMMAND}"}, {**split, "siblings": {}}),
        ("legacy nearest declaration", {_PRIMARY: _LEGACY, f"../{_PRIMARY}": primary_text},
         {}, legacy),
        ("invalid legacy HD", {_PRIMARY: invalid_hd}, {}, None),
        ("no declaration", {}, {}, None),
    )
    literal_primary, = read_hd(_LITERAL_PRIMARY)["ok"]["modules"]
    literal_command, = read_hd(_LITERAL_COMMAND)["ok"]["modules"]
    literal_files = {
        _PRIMARY: _LITERAL_PRIMARY.encode("utf-8"),
        _COMMAND: _LITERAL_COMMAND.encode("utf-8"),
        _PROJECT: _LITERAL_ROW.encode("utf-8"),
    }
    literal_split = {
        "source_path": _LITERAL_SOURCE,
        "primary": literal_primary,
        "siblings": {_COMMAND: literal_command},
        "metadata": {},
    }
    without_sibling = {
        **literal_split,
        "siblings": {},
        "metadata": {"tool": {"honest-check": {"role-owners": [{
            "source": _LITERAL_SOURCE,
            "definition": "read",
            "owner": "honest-check-command.hd::read",
        }]}}},
    }
    literal_cases = (
        ("non-UTF-8 declared sibling", _COMMAND, b"\xff", without_sibling),
        ("invalid declared sibling syntax", _COMMAND, b"module {", without_sibling),
        ("invalid package TOML syntax", _PROJECT, b"[", literal_split),
        ("non-UTF-8 package TOML", _PROJECT, b"\xff", literal_split),
    )
    fixtures = [
        (_SOURCE, _SOURCE_BYTES, label, {
            name: content.encode("utf-8") for name, content in files.items()
        }, links, expected)
        for label, files, links, expected in cases
    ] + [
        (_LITERAL_SOURCE, _LITERAL_SOURCE_BYTES, label,
         {**literal_files, replaced: content}, {}, expected)
        for label, replaced, content, expected in literal_cases
    ]
    observations = []
    with TemporaryDirectory() as directory:
        for index, (source_name, source_bytes, label, files, links, expected) in enumerate(fixtures):
            root = Path(directory) / str(index) / "honest-check" / "honest-check"
            source = root / source_name
            source.parent.mkdir(parents=True)
            source.write_bytes(source_bytes)
            for name, content in files.items():
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(content)
            for name, target in links.items():
                (root / name).symlink_to(target)
            observations.append((label, discover_declaration(str(source)), expected))
    messages = [
        f"discover_declaration ({label}) returned unexpected evidence"
        for label, _, _ in observations
    ]
    mismatches = [actual != expected for _, actual, expected in observations]
    return list(compress(messages, mismatches))
