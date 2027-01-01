import math
from honest_type import is_fault


def _no_match_chart_type(chart_type: str) -> dict:
    return {
        'code': 'chart_type_invalid',
        'message': f"render_svg_chart: expected chart_type in ('bar', 'stacked_bar', 'line', 'sparkline'), received {chart_type!r}",
    }

def _no_match_period_mode(period_mode: str) -> dict:
    return {
        'code': 'period_mode_invalid',
        'message': f"select_period_series: expected period_mode in ('annual', 'quarterly_ttm'), received {period_mode!r}",
    }

def validate_series_points(points: list[dict]) -> dict:
    has_points = len(points) >= 1
    labels = list(map(lambda r: str(r.get('label') or '').strip(), points))
    raw_vals = list(map(lambda r: r.get('value'), points))
    none_vals = list(filter(lambda v: v is None, raw_vals))
    bad_vals = list(filter(lambda v: v is not None and (math.isnan(v) or math.isinf(v)), raw_vals))
    checks = (
        (not has_points, lambda: {'code': 'series_empty', 'message': 'validate_series_points: expected non-empty points'}),
        (len(bad_vals) > 0, lambda: {'code': 'invalid_point_value', 'message': f"validate_series_points: invalid value in points: {bad_vals[0]}"}),
    )
    failed = next(filter(lambda p: p[0], checks), None)
    return {
        True: lambda: failed[1](),
        False: lambda: {
            'valid': True,
            'total_count': len(points),
            'missing_count': len(none_vals),
            'finite_count': len(raw_vals) - len(none_vals) - len(bad_vals),
            'min_val': min(list(map(float, filter(lambda v: v is not None, raw_vals))), default=0),
            'max_val': max(list(map(float, filter(lambda v: v is not None, raw_vals))), default=0),
        },
    }[failed is not None]()

def select_period_series(dataset: dict, period_mode: str) -> dict:
    allowed = ('annual', 'quarterly_ttm')
    checks = (
        (period_mode not in allowed, lambda: _no_match_period_mode(period_mode)),
    )
    failed = next(filter(lambda p: p[0], checks), None)
    period = dataset.get(period_mode) or []
    return {
        True: lambda: failed[1](),
        False: lambda: {
            True: lambda: {'code': 'series_missing', 'message': f"select_period_series: expected non-empty series list in dataset under key {period_mode!r}"},
            False: lambda: {'period_mode': period_mode, 'points': period},
        }[not period](),
    }[failed is not None]()

def render_svg_chart(spec: dict) -> dict:
    chart_type = str(spec.get('chart_type') or '').lower()
    width = int(spec.get('width') or 0)
    height = int(spec.get('height') or 0)
    title = str(spec.get('title') or '')
    points = list(spec.get('points') or [])
    allowed = ('bar', 'stacked_bar', 'line', 'sparkline')
    checks = (
        (chart_type not in allowed, lambda: _no_match_chart_type(chart_type)),
        (width <= 0, lambda: {'code': 'dimensions_invalid', 'message': 'render_svg_chart: expected width > 0'}),
        (height <= 0, lambda: {'code': 'dimensions_invalid', 'message': 'render_svg_chart: expected height > 0'}),
    )
    failed = next(filter(lambda p: p[0], checks), None)
    stats = validate_series_points(points)
    return {
        True: lambda: failed[1](),
        False: lambda: {
            True: lambda: stats,
            False: lambda: {
                'chart_type': chart_type,
                'width': width,
                'height': height,
                'missing_count': int(stats.get('missing_count') or 0),
                'svg': f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" data-chart-type="{chart_type}"><title>{title}</title>{"</g>".join(map(lambda r: f"<g data-label=\"{str(r.get("label") or '').replace("\"", "\\\"")}\"></g>", points))}</svg>',
            },
        }[is_fault(stats)](),
    }[failed is not None]()

def build_period_chart(request: dict) -> dict:
    dataset = dict(request.get('dataset') or {})
    period_mode = str(request.get('period_mode') or '')
    selected = select_period_series(dataset, period_mode)
    return {
        True: lambda: selected,
        False: lambda: render_svg_chart({
            'chart_type': str(request.get('chart_type') or ''),
            'width': request.get('width'),
            'height': request.get('height'),
            'title': str(request.get('title') or ''),
            'points': list(selected.get('points') or []),
        }),
    }[is_fault(selected)]()
