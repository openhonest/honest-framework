"""Deterministic conformance runner for honest-charts (generated from tests/test_honest_charts.py)."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT / 'src', ROOT / 'tests'):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from test_honest_charts import (
    test__fault,
    test__no_match_chart_type,
    test__no_match_period_mode,
    test__is_valid_point,
    test_validate_series_points,
    test_select_period_series,
    test__render_one_bar,
    test__render_bar_marks,
    test__line_coord,
    test__render_one_line_point,
    test__render_line_marks,
    test__render_svg_body,
    test_render_svg_chart,
    test_build_period_chart,
)


def run() -> int:
    test__fault()
    test__no_match_chart_type()
    test__no_match_period_mode()
    test__is_valid_point()
    test_validate_series_points()
    test_select_period_series()
    test__render_one_bar()
    test__render_bar_marks()
    test__line_coord()
    test__render_one_line_point()
    test__render_line_marks()
    test__render_svg_body()
    test_render_svg_chart()
    test_build_period_chart()
    print("honest-charts conformance: 14 tests passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(run())
