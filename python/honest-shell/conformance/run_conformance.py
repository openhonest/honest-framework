"""Deterministic conformance runner for honest-shell (generated from tests/test_honest_shell.py)."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT / 'src', ROOT / 'tests'):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from test_honest_shell import (
    test__fault,
    test__no_match_workspace_side,
    test__no_match_view_state,
    test_filter_accessible_routes,
    test_evaluate_staleness,
    test_resolve_view_shell,
    test_is_menu_entry_allowed,
    test__keep_menu_group,
    test_filter_single_menu_entry,
    test_filter_menu_entries,
    test__resolve_shell_staleness,
    test_build_shell_context,
)


def run() -> int:
    test__fault()
    test__no_match_workspace_side()
    test__no_match_view_state()
    test_filter_accessible_routes()
    test_evaluate_staleness()
    test_resolve_view_shell()
    test_is_menu_entry_allowed()
    test__keep_menu_group()
    test_filter_single_menu_entry()
    test_filter_menu_entries()
    test__resolve_shell_staleness()
    test_build_shell_context()
    print("honest-shell conformance: 12 tests passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(run())
