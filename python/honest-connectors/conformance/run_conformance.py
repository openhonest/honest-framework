"""Deterministic conformance runner for honest-connectors (generated from tests/test_honest_connectors.py)."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT / 'src', ROOT / 'tests'):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from test_honest_connectors import (
    test__fault,
    test__no_match_feed_origin,
    test__no_match_quarantine_reason,
    test__build_freshness_result,
    test_evaluate_feed_freshness,
    test_classify_field_presence,
    test_route_uncovered_records,
    test__route_snapshot_after_freshness,
    test_process_feed_snapshot,
)


def run() -> int:
    test__fault()
    test__no_match_feed_origin()
    test__no_match_quarantine_reason()
    test__build_freshness_result()
    test_evaluate_feed_freshness()
    test_classify_field_presence()
    test_route_uncovered_records()
    test__route_snapshot_after_freshness()
    test_process_feed_snapshot()
    print("honest-connectors conformance: 9 tests passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(run())
