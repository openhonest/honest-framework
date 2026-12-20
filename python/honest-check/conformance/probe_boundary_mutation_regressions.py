"""Exercise the public boundary outcomes that legacy mutations changed."""

from itertools import compress
from pathlib import Path
from tempfile import TemporaryDirectory

from honest_check.boundary import (
    _recognized,
    discover_files,
    read_declaration,
    resolve_project_config,
)


# inherits: hd=python/honest-check/honest-check-command.hd::_recognized -> feature=specs/features/honest-check.feature::_recognized
# inherits: hd=python/honest-check/honest-check-command.hd::discover_files -> feature=specs/features/honest-check.feature::discover_files
# inherits: hd=python/honest-check/honest-check-command.hd::read_declaration -> feature=specs/features/honest-check.feature::read_declaration
# inherits: hd=python/honest-check/honest-check-command.hd::resolve_project_config -> feature=specs/features/honest-check.feature::resolve_project_config
def probe_boundary_mutation_regressions() -> list[str]:
    levels = ("Structural", "Boundary", "Typed", "Declared", "", "other")
    expected_levels = ("Structural", "Boundary", "Typed", "Declared", "Declared", "Declared")
    actual_levels = tuple(resolve_project_config({"adoption": level})["adoption"] for level in levels)
    paths = ("svc/provider.ts", "svc/view.tsx", "svc/other.php", "svc/provider")
    recognized = tuple(map(_recognized, paths))

    with TemporaryDirectory() as directory:
        root = Path(directory)
        kept = root / "kept.py"
        excluded = root / "excluded.py"
        unknown = root / "unknown.txt"
        missing = root / "missing.py"
        invalid = root / "invalid.hd"
        for path in (kept, excluded, unknown):
            path.touch()
        invalid.write_text("module {", encoding="utf-8")
        discovered = discover_files(
            [str(path) for path in (kept, excluded, unknown, missing)],
            ["excluded.py"],
        )
        reason = read_declaration(str(invalid))
        expected_reason = (
            f"honest-design could not parse {invalid}: "
            "{'is_err': True, 'code': 'hd_syntax_error', 'message': 'Malformed .hd at line 1, column 1', "
            "'category': 'client', 'results': [], 'detail': {'line': 1, 'col': 1}}"
        )

    return list(compress(
        [
            f"project adoption levels: expected {expected_levels!r}, got {actual_levels!r}",
            f"recognized source suffixes: got {recognized!r}",
            f"explicit paths: expected only the eligible existing file, got {discovered!r}",
            f"invalid declaration: expected {expected_reason!r}, got {reason!r}",
        ],
        [
            actual_levels != expected_levels,
            recognized != (False, False, True, False),
            discovered != [str(kept)],
            reason != expected_reason,
        ],
    ))
