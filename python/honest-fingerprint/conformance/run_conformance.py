"""Deterministic conformance runner for honest-fingerprint (generated from tests/test_honest_fingerprint.py)."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT / 'src', ROOT / 'tests'):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from test_honest_fingerprint import (
    test__fault,
    test__no_match_hash_algo,
    test__no_match_visit_outcome,
    test__is_json_safe,
    test_canonicalize_record,
    test_compute_fingerprint,
    test_verify_fingerprint,
    test__is_utc_timestamp,
    test_record_visit_entry,
)


def run() -> int:
    test__fault()
    test__no_match_hash_algo()
    test__no_match_visit_outcome()
    test__is_json_safe()
    test_canonicalize_record()
    test_compute_fingerprint()
    test_verify_fingerprint()
    test__is_utc_timestamp()
    test_record_visit_entry()
    print("honest-fingerprint conformance: 9 tests passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(run())
