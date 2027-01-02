"""Deterministic conformance runner for honest-files (generated from tests/test_honest_files.py)."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT / 'src', ROOT / 'tests'):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from test_honest_files import (
    test__fault,
    test__no_match_scan_verdict,
    test__no_match_mime_type,
    test__is_safe_filename,
    test_sniff_magic_bytes,
    test_validate_upload_intake,
    test_evaluate_scan_transition,
    test__sign_access_token,
    test_issue_signed_access,
    test_process_file_lifecycle,
)


def run() -> int:
    test__fault()
    test__no_match_scan_verdict()
    test__no_match_mime_type()
    test__is_safe_filename()
    test_sniff_magic_bytes()
    test_validate_upload_intake()
    test_evaluate_scan_transition()
    test__sign_access_token()
    test_issue_signed_access()
    test_process_file_lifecycle()
    print("honest-files conformance: 10 tests passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(run())
