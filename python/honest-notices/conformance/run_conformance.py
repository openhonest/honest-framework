"""Deterministic conformance runner for honest-notices (generated from tests/test_honest_notices.py)."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT / 'src', ROOT / 'tests'):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from test_honest_notices import (
    test__fault,
    test__no_match_notice_severity,
    test__no_match_closure_reason,
    test__classify_window_status,
    test__build_notice_result,
    test_evaluate_notice_window,
    test_dismiss_notice,
    test__select_active_visible,
    test_filter_visible_notices,
    test_record_exception_closure,
)


def run() -> int:
    test__fault()
    test__no_match_notice_severity()
    test__no_match_closure_reason()
    test__classify_window_status()
    test__build_notice_result()
    test_evaluate_notice_window()
    test_dismiss_notice()
    test__select_active_visible()
    test_filter_visible_notices()
    test_record_exception_closure()
    print("honest-notices conformance: 10 tests passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(run())
