import html
import math
from collections.abc import Mapping, Sequence
from honest_type import is_fault

chart_types = frozenset(('bar', 'stacked_bar', 'line', 'sparkline'))
period_modes = frozenset(('annual', 'quarterly_ttm'))

_is_mapping = lambda value: isinstance(value, Mapping)
_is_str = lambda value: isinstance(value, str)
_is_int = lambda value: isinstance(value, int) and not isinstance(value, bool)
_is_number = lambda value: isinstance(value, (int, float)) and not isinstance(value, bool)
_is_list_like = lambda value: isinstance(value, Sequence) and not isinstance(value, (str, bytes, bytearray))

def _fault(code: str, message: str) -> dict:
    return {"is_err": True, "code": code, "message": message}

def _no_match_chart_type(chart_type: any) -> dict:
    return _fault(
        "chart_type_invalid",
        f"render_svg_chart: expected chart_type in {sorted(chart_types)!r}, received {chart_type!r}",
    )

def _no_match_period_mode(period_mode: any) -> dict:
    return _fault("period_mode_invalid", f"select_period_series: expected period_mode in {sorted(period_modes)!r}, received {period_mode!r}")

def _is_valid_point(point: any) -> bool:
    return (
        _is_mapping(point)
        and _is_str(point.get("label"))
        and (point.get("value") is None or (_is_number(point.get("value")) and math.isfinite(point.get("value"))))
    )

def validate_series_points(points: any) -> dict:
    items = {True: lambda: list(points), False: lambda: []}[_is_list_like(points)]()
    checks = (
        ((not _is_list_like(points) or len(items) == 0), lambda: _fault("series_empty", "validate_series_points: expected non-empty list of points")),
        (not all(map(_is_valid_point, items)), lambda: _fault("invalid_point_value", "validate_series_points: invalid point structure or non-finite value")),
    )
    failed = next(filter(lambda p: p[0], checks), None)
    return {
        True: lambda: failed[1](),
        False: lambda: (
            lambda raw_vals: (
                lambda finite_vals: {
                    "valid": True,
                    "total_count": len(items),
                    "missing_count": len(items) - len(finite_vals),
                    "finite_count": len(finite_vals),
                    "min_val": min(finite_vals, default=0.0),
                    "max_val": max(finite_vals, default=0.0),
                }
            )(list(map(float, filter(lambda v: v is not None, raw_vals))))
        )(list(map(lambda r: r.get("value"), items)))
    }[failed is not None]()

def select_period_series(dataset: any, period_mode: any) -> dict:
    d = {True: lambda: dataset, False: lambda: {}}[_is_mapping(dataset)]()
    mode = {True: lambda: period_mode.strip().lower(), False: lambda: ""}[_is_str(period_mode)]()
    checks = (
        ((not _is_mapping(dataset)), lambda: _fault("dataset_invalid", "select_period_series: expected mapping dataset")),
        (is_fault(d), lambda: d),
        ((not _is_str(period_mode) or mode not in period_modes), lambda: _no_match_period_mode(period_mode)),
        ((not _is_list_like(d.get(mode)) or len(list(d.get(mode) or [])) == 0), lambda: _fault("series_missing", f"select_period_series: missing or empty series for {mode!r}")),
    )
    failed = next(filter(lambda p: p[0], checks), None)
    return {
        True: lambda: failed[1](),
        False: lambda: {"period_mode": mode, "points": list(d.get(mode) or [])},
    }[failed is not None]()

def _render_one_bar(idx: int, point: dict, step: float, bw: float, height: int, scale: float) -> str:
    lbl = html.escape(str(point.get("label") or ""), quote=True)
    val = point.get("value")
    x = round(idx * step + step * 0.15, 2)
    w = round(bw, 2)
    return {True: lambda: f'<g data-label="{lbl}" data-missing="true"/>', False: lambda: (lambda h: f'<rect x="{x}" y="{round(height - h, 2)}" width="{w}" height="{h}" data-label="{lbl}" data-value="{val}"/>')(max(1.0, round((max(0.0, float(val)) / scale) * max(1, height - 10), 2)))}[val is None]()

def _render_bar_marks(points, width, height, max_val):
    n = max(1, len(points))
    step = width / n
    bw = max(1.0, step * 0.7)
    scale = max(float(max_val), 1.0)
    return "".join(map(lambda pair: _render_one_bar(pair[0], pair[1], step, bw, height, scale), enumerate(points)))

def _line_coord(idx: int, point: dict, denom: int, width: int, height: int, scale: float) -> str:
    val = point.get("value")
    x = round((idx / denom) * max(1, width - 20) + 10, 2)
    return {True: lambda: "", False: lambda: f"{x},{round(height - 10 - (max(0.0, float(val)) / scale) * max(1, height - 20), 2)}"}[val is None]()

def _render_one_line_point(idx: int, point: dict, denom: int, width: int, height: int, scale: float) -> str:
    lbl = html.escape(str(point.get("label") or ""), quote=True)
    val = point.get("value")
    x = round((idx / denom) * max(1, width - 20) + 10, 2)
    return {True: lambda: f'<g data-label="{lbl}" data-missing="true"/>', False: lambda: f'<circle cx="{x}" cy="{round(height - 10 - (max(0.0, float(val)) / scale) * max(1, height - 20), 2)}" r="2" data-label="{lbl}" data-value="{val}"/>'}[val is None]()

def _render_line_marks(points, width, height, max_val):
    n = max(1, len(points))
    denom = max(1, n - 1)
    scale = max(float(max_val), 1.0)
    coords = " ".join(map(lambda t: _line_coord(t[0], t[1], denom, width, height, scale), enumerate(points)))
    poly = {True: lambda: f'<polyline fill="none" stroke="currentColor" stroke-width="2" points="{coords}"/>', False: lambda: ""}[bool(coords)]()
    marks = "".join(map(lambda t: _render_one_line_point(t[0], t[1], denom, width, height, scale), enumerate(points)))
    return poly + marks

def _render_svg_body(ctype: str, points: list[dict], width: int, height: int, title: str, stats: dict) -> dict:
    esc_title = html.escape(title, quote=True)
    HANDLERS = {
        'bar': lambda: _render_bar_marks(points, width, height, stats["max_val"]),
        'stacked_bar': lambda: _render_bar_marks(points, width, height, stats["max_val"]),
        'line': lambda: _render_line_marks(points, width, height, stats["max_val"]),
        'sparkline': lambda: _render_line_marks(points, width, height, stats["max_val"]),
    }
    marks = HANDLERS[ctype]()
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" data-chart-type="{ctype}"><title>{esc_title}</title>{marks}</svg>'
    return {"chart_type": ctype, "width": width, "height": height, "missing_count": stats["missing_count"], "svg": svg}

def render_svg_chart(spec: any) -> dict:
    d = {True: lambda: spec, False: lambda: {}}[_is_mapping(spec)]()
    raw_ct = d.get("chart_type")
    w = d.get("width")
    h = d.get("height")
    t = d.get("title")
    pts = d.get("points")
    checks = (
        ((not _is_mapping(spec) and is_fault(spec)), lambda: spec),
        ((not _is_mapping(spec)), lambda: _fault("spec_invalid", "render_svg_chart: expected mapping spec")),
        ((not _is_str(raw_ct) or raw_ct.lower() not in chart_types), lambda: _no_match_chart_type(raw_ct)),
        ((not _is_int(w) or w <= 0 or not _is_int(h) or h <= 0), lambda: _fault("dimensions_invalid", f"render_svg_chart: expected positive width and height, received width={w!r}, height={h!r}")),
        ((t is not None and not _is_str(t)), lambda: _fault("title_invalid", f"render_svg_chart: expected str title or None, received {t!r}")),
    )
    failed = next(filter(lambda p: p[0], checks), None)
    return {
        True: lambda: failed[1](),
        False: lambda: (
            lambda stats: {True: lambda: stats, False: lambda: _render_svg_body(raw_ct.lower(), list(pts), w, h, "" + {True: lambda: str(t), False: lambda: ""}[t is not None](), stats)}[is_fault(stats)]()
        )(validate_series_points(pts)),
    }[failed is not None]()

def build_period_chart(request: any) -> dict:
    d = {True: lambda: request, False: lambda: {}}[_is_mapping(request)]()
    dataset = d.get("dataset")
    period_mode = d.get("period_mode")
    checks = (
        ((not _is_mapping(request)), lambda: _fault("request_invalid", "build_period_chart: expected mapping request")),
        (is_fault(d), lambda: d),
    )
    failed = next(filter(lambda p: p[0], checks), None)
    return {
        True: lambda: failed[1](),
        False: lambda: (
            lambda selected: {True: lambda: selected, False: lambda: render_svg_chart({"chart_type": d.get("chart_type"), "width": d.get("width"), "height": d.get("height"), "title": d.get("title"), "points": selected["points"]})}[is_fault(selected)]()
        )(select_period_series(dataset, period_mode)),
    }[failed is not None]()
