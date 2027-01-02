from honest_charts.domain import _fault, _no_match_chart_type, _no_match_period_mode, _is_valid_point, validate_series_points, select_period_series, _render_one_bar, _render_bar_marks, _line_coord, _render_one_line_point, _render_line_marks, _render_svg_body, render_svg_chart, build_period_chart


def test__fault():
    assert _fault('c', 'm') == {'is_err': True, 'code': 'c', 'message': 'm'}


def test__no_match_chart_type():
    res = _no_match_chart_type('pie')
    assert res['is_err'] is True and res['code'] == 'chart_type_invalid' and 'pie' in res['message']


def test__no_match_period_mode():
    res = _no_match_period_mode('weekly')
    assert res['is_err'] is True and res['code'] == 'period_mode_invalid' and 'weekly' in res['message']


def test__is_valid_point():
    assert _is_valid_point({'label': 'Q1', 'value': 10}) is True
    assert _is_valid_point({'label': 'Q2', 'value': None}) is True
    assert _is_valid_point({'label': 'Q3', 'value': float('nan')}) is False
    assert _is_valid_point({'label': 'Q4', 'value': '12'}) is False
    assert _is_valid_point({'label': 'Q5', 'value': True}) is False
    assert _is_valid_point(None) is False


def test_validate_series_points():
    ok = validate_series_points([{'label': 'Q1', 'value': 10}, {'label': 'Q2', 'value': None}, {'label': 'Q3', 'value': 25}])
    assert ok == {'valid': True, 'total_count': 3, 'missing_count': 1, 'finite_count': 2, 'min_val': 10.0, 'max_val': 25.0}
    assert validate_series_points([])['code'] == 'series_empty'
    assert validate_series_points(None)['code'] == 'series_empty'
    assert validate_series_points([{'label': 'Q1', 'value': float('nan')}])['code'] == 'invalid_point_value'
    assert validate_series_points([{'label': 'Q1', 'value': '12'}])['code'] == 'invalid_point_value'


def test_select_period_series():
    ok = select_period_series({'annual': [{'label': '2025', 'value': 10}]}, 'annual')
    assert ok == {'period_mode': 'annual', 'points': [{'label': '2025', 'value': 10}]}
    assert select_period_series(None, 'annual')['code'] == 'dataset_invalid'
    assert select_period_series({'is_err': True, 'code': 'up', 'message': 'm'}, 'annual')['code'] == 'up'
    assert select_period_series({'annual': []}, 'annual')['code'] == 'series_missing'
    assert select_period_series({'annual': [{'label': '2025', 'value': 10}]}, 'daily')['code'] == 'period_mode_invalid'


def test__render_one_bar():
    assert '<rect ' in _render_one_bar(0, {'label': 'Q1', 'value': 10}, 50.0, 35.0, 100, 20.0)
    assert 'data-missing="true"' in _render_one_bar(1, {'label': 'x"y', 'value': None}, 50.0, 35.0, 100, 20.0)


def test__render_bar_marks():
    out = _render_bar_marks([{'label': 'Q1', 'value': 10}, {'label': 'x" onload="1', 'value': None}], 200, 100, 20.0)
    assert '<rect ' in out and 'data-missing="true"' in out and 'onload="1' not in out


def test__line_coord():
    assert ',' in _line_coord(0, {'label': 'Q1', 'value': 10}, 2, 200, 100, 20.0)
    assert _line_coord(1, {'label': 'Q2', 'value': None}, 2, 200, 100, 20.0) == ''


def test__render_one_line_point():
    assert '<circle ' in _render_one_line_point(0, {'label': 'Q1', 'value': 10}, 2, 200, 100, 20.0)
    assert 'data-missing="true"' in _render_one_line_point(1, {'label': 'Q2', 'value': None}, 2, 200, 100, 20.0)


def test__render_line_marks():
    out = _render_line_marks([{'label': 'Q1', 'value': 10}, {'label': 'Q2', 'value': 20}, {'label': 'Q3', 'value': None}], 200, 100, 20.0)
    assert '<polyline ' in out and '<circle ' in out and 'data-missing="true"' in out


def test__render_svg_body():
    pts = [{'label': 'Q1', 'value': 10}]
    st = {'missing_count': 0, 'max_val': 10.0}
    assert '<rect ' in _render_svg_body('bar', pts, 200, 100, '<b>T</b>', st)['svg']
    assert '<polyline ' in _render_svg_body('line', pts, 200, 100, 'T', st)['svg']


def test_render_svg_chart():
    pts = [{'label': 'Q1', 'value': 10}, {'label': 'Q2', 'value': 25}, {'label': 'Q3', 'value': 15}]
    b = render_svg_chart({'chart_type': 'bar', 'width': 300, 'height': 120, 'title': '<script>x</script>', 'points': pts})
    l = render_svg_chart({'chart_type': 'line', 'width': 300, 'height': 120, 'title': 'Trend', 'points': pts})
    assert '<rect ' in b['svg'] and '<script>' not in b['svg'] and '&lt;script&gt;' in b['svg']
    assert '<polyline ' in l['svg'] and '<circle ' in l['svg']
    assert render_svg_chart(None)['code'] == 'spec_invalid'
    assert render_svg_chart({'chart_type': 'pie', 'width': 300, 'height': 120, 'title': 'T', 'points': pts})['code'] == 'chart_type_invalid'
    assert render_svg_chart({'chart_type': 'bar', 'width': 'wide', 'height': 120, 'title': 'T', 'points': pts})['code'] == 'dimensions_invalid'
    assert render_svg_chart({'chart_type': 'bar', 'width': 300, 'height': 0, 'title': 'T', 'points': pts})['code'] == 'dimensions_invalid'
    assert render_svg_chart({'chart_type': 'bar', 'width': 300, 'height': 120, 'title': 99, 'points': pts})['code'] == 'title_invalid'
    assert render_svg_chart({'chart_type': 'bar', 'width': 300, 'height': 120, 'title': 'T', 'points': []})['code'] == 'series_empty'


def test_build_period_chart():
    req = {'dataset': {'quarterly_ttm': [{'label': 'Q1', 'value': 10}, {'label': 'Q2', 'value': 20}]}, 'period_mode': 'quarterly_ttm', 'chart_type': 'sparkline', 'width': 240, 'height': 80, 'title': 'Spark'}
    ok = build_period_chart(req)
    assert ok['chart_type'] == 'sparkline' and '<polyline ' in ok['svg']
    assert build_period_chart(None)['code'] == 'request_invalid'
    assert build_period_chart({**req, 'period_mode': 'bad'})['code'] == 'period_mode_invalid'

