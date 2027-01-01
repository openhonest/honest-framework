from honest_charts.domain import _no_match_chart_type, _no_match_period_mode, validate_series_points, select_period_series, render_svg_chart, build_period_chart


def test_no_match_chart_type_invalid():
    bad = 'unknown-chart'
    res = _no_match_chart_type(bad)
    assert res['code'] == 'chart_type_invalid'
    assert 'render_svg_chart' in res['message']
    assert bad in res['message']

def test_no_match_chart_type_empty():
    res = _no_match_chart_type('')
    assert res['code'] == 'chart_type_invalid'
    assert 'render_svg_chart' in res['message']
    assert '' in res['message']

def test_no_match_period_mode_invalid():
    bad = 'unknown_period'
    res = _no_match_period_mode(bad)
    assert res['code'] == 'period_mode_invalid'
    assert 'select_period_series' in res['message']
    assert bad in res['message']

def test_no_match_period_mode_empty():
    res = _no_match_period_mode('')
    assert res['code'] == 'period_mode_invalid'
    assert 'select_period_series' in res['message']
    assert '' in res['message']

def test_validate_series_points_happy():
    points = [{'label': 'A', 'value': 10}, {'label': 'B', 'value': None}]
    res = validate_series_points(points)
    assert res['valid'] is True
    assert res['total_count'] == 2
    assert res['missing_count'] == 1
    assert res['finite_count'] == 1
    assert res['min_val'] == 10
    assert res['max_val'] == 10

def test_validate_series_points_fault():
    res = validate_series_points([])
    assert res['code'] == 'series_empty'
    assert 'message' in res and bool(res['message'])

def test_select_period_series_happy():
    dataset = {'annual': [{'label': 'A', 'value': 10}, {'label': 'B', 'value': None}]}
    res = select_period_series(dataset, 'annual')
    assert res['period_mode'] == 'annual'
    assert len(res['points']) == 2

def test_select_period_series_fault():
    bad = select_period_series({'annual': []}, 'annual')
    assert bad['code'] == 'series_missing'
    unknown = select_period_series({}, 'mystery_mode')
    assert unknown['code'] == 'period_mode_invalid'

def test_render_svg_chart_happy():
    spec = {'chart_type': 'bar', 'width': 200, 'height': 100, 'title': "Sales", 'points': [{'label': "Jan", 'value': 12}, {'label': "Feb", 'value': None}]}
    res = render_svg_chart(spec)
    assert res['chart_type'] == 'bar'
    assert res['width'] == 200
    assert res['height'] == 100
    assert res['missing_count'] == 1
    assert '<svg' in res['svg']
    assert '</svg>' in res['svg']
    assert '<title>Sales</title>' in res['svg']
    assert '<g data-label="Jan"' in res['svg']
    assert '<g data-label="Feb"' in res['svg']

def test_render_svg_chart_fault():
    bad_spec = {'chart_type': "mystery", 'width': -5, 'height': 100, 'title': "", 'points': []}
    res = render_svg_chart(bad_spec)
    assert res['code'] == 'chart_type_invalid'
    assert 'message' in res and bool(res['message'])
    assert "mystery" in res['message']

def test_build_period_chart_happy():
    dataset = {'annual': [{'label': 'A', 'value': 10}, {'label': 'B', 'value': None}]}
    res = build_period_chart({'dataset': dataset, 'period_mode': 'annual', 'chart_type': 'bar', 'width': 200, 'height': 100, 'title': "Sample"})
    assert res['chart_type'] == 'bar'
    assert res['width'] == 200
    assert res['height'] == 100
    assert res['missing_count'] == 1
    assert '<svg' in res['svg']
    assert '</svg>' in res['svg']
    assert '<title>Sample</title>' in res['svg']

def test_build_period_chart_fault():
    res = build_period_chart({'dataset': {}, 'period_mode': 'invalid-mode', 'chart_type': 'mystery-chart', 'width': -5, 'height': 0})
    assert res['code'] == 'period_mode_invalid'
    assert 'select_period_series' in res['message']
    assert 'invalid-mode' in res['message']

def test_validate_series_points_mut_r1_min_max():
    row = {'label': "A", 'value': 7}
    res = validate_series_points([row])
    assert res['valid'] is True
    assert res['min_val'] == 7
    assert res['max_val'] == 7
    assert validate_series_points([])['code'] == 'series_empty'
    bad = validate_series_points([{'label': "A", 'value': float('nan')}])
    assert bad['code'] == 'invalid_point_value'
    assert 'nan' in bad['message']

def test_validate_series_points_mut_r1_boundaries():
    row = {'label': " ", 'value': 7}
    res = validate_series_points([row])
    assert res['valid'] is True
    assert res['total_count'] == 1
    assert res['missing_count'] == 0
    assert res['finite_count'] == 1
    assert res['min_val'] == 7
    assert res['max_val'] == 7
    assert validate_series_points([])['code'] == 'series_empty'
    assert validate_series_points([{'label': 'A', 'value': float('nan')}])['code'] == 'invalid_point_value'

def test_validate_series_points_mut_r1_faults_and_coverage():
    res = validate_series_points([{'label': 'A', 'value': None}, {'label': '', 'value': 7}])
    assert res['valid'] is True
    assert res['missing_count'] == 1
    bad = validate_series_points([{'label': 'A', 'value': float('inf')}])
    assert bad['code'] == 'invalid_point_value'
    assert 'inf' in bad['message']
    assert validate_series_points([{'label': " \t", 'value': 7}])['valid'] is True

def test_validate_series_points_mut_r1_label_faults():
    assert validate_series_points([{'label': "", 'value': 7}])['valid'] is True
    assert validate_series_points([{'label': None, 'value': 7}])['valid'] is True
    assert validate_series_points([{'value': 7}])['valid'] is True

def test_validate_series_points_mut_r2_1():
    points = [{'label': 'Test', 'value': 10}]
    res = validate_series_points(points)
    assert res == {
        'valid': True,
        'total_count': 1,
        'missing_count': 0,
        'finite_count': 1,
        'min_val': 10.0,
        'max_val': 10.0,
    }

def test_validate_series_points_mut_r2_2():
    points = [{'label': '', 'value': 10}]
    res = validate_series_points(points)
    assert res == {
        'valid': True,
        'total_count': 1,
        'missing_count': 0,
        'finite_count': 1,
        'min_val': 10.0,
        'max_val': 10.0,
    }

def test_validate_series_points_mut_r2_3():
    points = [{'label': 'Test', 'value': None}]
    res = validate_series_points(points)
    assert res == {
        'valid': True,
        'total_count': 1,
        'missing_count': 1,
        'finite_count': 0,
        'min_val': 0,
        'max_val': 0,
    }
