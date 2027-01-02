"""Deterministic conformance runner for honest-prefs (generated from tests/test_honest_prefs.py)."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT / 'src', ROOT / 'tests'):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from test_honest_prefs import (
    test__fault,
    test__no_match_appearance,
    test__no_match_setting_kind,
    test_validate_user_prefs,
    test__validate_integer_setting,
    test__validate_kind_value,
    test_validate_org_setting,
    test_apply_setting_change,
)


def run() -> int:
    test__fault()
    test__no_match_appearance()
    test__no_match_setting_kind()
    test_validate_user_prefs()
    test__validate_integer_setting()
    test__validate_kind_value()
    test_validate_org_setting()
    test_apply_setting_change()
    print("honest-prefs conformance: 8 tests passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(run())
