"""Deterministic conformance runner for honest-rules (generated from tests/test_honest_rules.py)."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT / 'src', ROOT / 'tests'):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from test_honest_rules import (
    test__fault,
    test__no_match_operator,
    test__no_match_severity,
    test_validate_rule_def,
    test__apply_operator,
    test__evaluate_checked_rule,
    test_evaluate_rule,
    test_summarize_firing_window,
    test__assemble_rule_batch,
    test_run_rule_batch,
)


def run() -> int:
    test__fault()
    test__no_match_operator()
    test__no_match_severity()
    test_validate_rule_def()
    test__apply_operator()
    test__evaluate_checked_rule()
    test_evaluate_rule()
    test_summarize_firing_window()
    test__assemble_rule_batch()
    test_run_rule_batch()
    print("honest-rules conformance: 10 tests passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(run())
