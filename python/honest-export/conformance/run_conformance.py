"""Deterministic conformance runner for honest-export (generated from tests/test_honest_export.py)."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT / 'src', ROOT / 'tests'):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from test_honest_export import (
    test__fault,
    test__no_match_export_format,
    test_validate_export_spec,
    test_escape_csv_cell,
    test_serialize_csv_rows,
    test__package_csv,
    test__package_format,
    test_build_export_package,
)


def run() -> int:
    test__fault()
    test__no_match_export_format()
    test_validate_export_spec()
    test_escape_csv_cell()
    test_serialize_csv_rows()
    test__package_csv()
    test__package_format()
    test_build_export_package()
    print("honest-export conformance: 8 tests passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(run())
