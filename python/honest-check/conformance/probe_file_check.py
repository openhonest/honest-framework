# scenario: file_check
# inherits: hd=python/honest-check/honest-check-command.hd::file_check -> feature=specs/features/honest-check.feature::file_check
"""Exercise file-check evidence pairing."""

from copy import deepcopy
from itertools import compress
from pathlib import Path
from tomllib import loads

from honest_check.context import assemble_context
from honest_design import read_hd
from honest_parse import read_root_node

_SOURCE_PATH = "src/honest_check/boundary.py"
_PACKAGE_PATH = "python/honest-check"
_PRIMARY = "honest-check.hd"
_SIBLING = "honest-check-command.hd"
_SOURCE = b"def read_format_manifest(path):\n    try:\n        pass\n    except ValueError:\n        pass\n"
_LEGACY = """module honest-check
  note "Legacy single-declaration fixture."
  inputs = { "file" : "A format manifest." }
  type FormatVocabulary = list<str> note "Format names for the fixture."
  reader fn read_format_manifest : (path: str) -> FormatVocabulary | NOTHING side_effect reads "file" note "Read a format manifest."
"""
_OWNERSHIP = """
[[tool.honest-check.role-owners]]
source = "src/honest_check/boundary.py"
definition = "read_format_manifest"
owner = "honest-check-command.hd::read_format_manifest"
"""


def probe_file_check():
    """Preserve the complete context and the legacy, split, or absent declaration."""
    try:  # honest: ignore HC-P002: the probe boundary reports the missing-function baseline
        from honest_check.orchestrate import file_check
    except ImportError as exc:
        return [f"cannot import file_check: {exc}"]

    repo = Path(__file__).resolve().parents[3]
    package = repo / _PACKAGE_PATH
    legacy = read_hd(_LEGACY)["ok"]["modules"][0]
    primary = read_hd((package / _PRIMARY).read_text(encoding="utf-8"))["ok"]["modules"][0]
    sibling = read_hd((package / _SIBLING).read_text(encoding="utf-8"))["ok"]["modules"][0]
    split = {
        "source_path": _SOURCE_PATH,
        "primary": primary,
        "siblings": {_SIBLING: sibling},
        "metadata": loads(_OWNERSHIP),
    }
    root = read_root_node(_SOURCE, "python")
    config = {}
    failures = []
    for kind, declaration in (("legacy", legacy), ("split", split), ("absent", None)):
        context = assemble_context(root, _SOURCE, _SOURCE_PATH, config.copy())
        expected_context = assemble_context(root, _SOURCE, _SOURCE_PATH, config.copy())
        expected_declaration = deepcopy(declaration)
        result = file_check(context=context, declaration=declaration)
        failures.extend(compress(
            (
                f"{kind}: expected exactly the context and declaration fields",
                f"{kind}: expected the supplied context to be returned unchanged",
                f"{kind}: expected the supplied declaration to be returned unchanged",
            ),
            (
                result.keys() != {"context", "declaration"},
                result.get("context") is not context or context != expected_context,
                result.get("declaration") is not declaration or declaration != expected_declaration,
            ),
        ))
    return failures
