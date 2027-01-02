from honest_export.domain import _fault, _no_match_export_format, validate_export_spec, escape_csv_cell, serialize_csv_rows, _package_csv, _package_format, build_export_package


def test__fault():
    assert _fault('c', 'm') == {'is_err': True, 'code': 'c', 'message': 'm'}


def test__no_match_export_format():
    res = _no_match_export_format('xlsx')
    assert res['is_err'] is True and res['code'] == 'export_format_invalid'


def test_validate_export_spec():
    s = {'unit_slug': 'book', 'scope_slug': 'all', 'date_stamp': '20270101', 'fmt': 'csv', 'columns': [{'key': 'a', 'header': 'A'}]}
    assert validate_export_spec(s)['filename'] == 'book-all-20270101.csv'
    assert validate_export_spec(None)['code'] == 'spec_invalid'
    assert validate_export_spec({'is_err': True, 'code': 'up', 'message': 'm'})['code'] == 'up'
    assert validate_export_spec({**s, 'unit_slug': ''})['code'] == 'unit_slug_missing'
    assert validate_export_spec({**s, 'scope_slug': ''})['code'] == 'scope_slug_missing'
    assert validate_export_spec({**s, 'date_stamp': '2027'})['code'] == 'date_stamp_invalid'
    assert validate_export_spec({**s, 'fmt': 'xlsx'})['code'] == 'export_format_invalid'
    assert validate_export_spec({**s, 'columns': []})['code'] == 'columns_invalid'


def test_escape_csv_cell():
    assert escape_csv_cell('plain') == 'plain'
    assert escape_csv_cell('a,"b"') == '"a,""b"""'
    assert escape_csv_cell(None) == ''
    assert escape_csv_cell(42) == '42'


def test_serialize_csv_rows():
    ok = serialize_csv_rows([{'key': 'a', 'header': 'A'}, {'key': 'b', 'header': 'B'}], [{'a': 'x'}])
    assert ok == {'csv_text': 'A,B\nx,', 'row_count': 1, 'column_count': 2}
    assert serialize_csv_rows([], [])['code'] == 'columns_invalid'
    assert serialize_csv_rows(None, [])['code'] == 'columns_invalid'
    assert serialize_csv_rows([{'key': 'a', 'header': 'A'}], None)['code'] == 'rows_invalid'


def test__package_csv():
    v = {'filename': 'b.csv', 'fmt': 'csv', 'columns': [{'key': 'a', 'header': 'A'}]}
    assert _package_csv(v, [{'a': 'x'}], 1)['payload'] == 'A\nx'


def test__package_format():
    v = {'filename': 'b.pdf', 'fmt': 'pdf', 'columns': [{'key': 'a', 'header': 'A'}]}
    assert _package_format(v, [{'a': 'x'}], 1)['renderer'] == 'pdf-renderer'


def test_build_export_package():
    s = {'unit_slug': 'book', 'scope_slug': 'all', 'date_stamp': '20270101', 'fmt': 'csv', 'columns': [{'key': 'a', 'header': 'A'}]}
    ok = build_export_package(s, [{'a': 'x'}], 1)
    assert ok['media_type'] == 'text/csv; charset=utf-8' and ok['payload'] == 'A\nx'
    pdf = build_export_package({**s, 'fmt': 'pdf'}, [{'a': 'x'}], 1)
    assert pdf['media_type'] == 'application/pdf' and pdf['renderer'] == 'pdf-renderer'
    assert build_export_package(s, [{'a': 'x'}], 2)['code'] == 'export_row_count_mismatch'
    assert build_export_package(s, None, 0)['code'] == 'rows_invalid'
    assert build_export_package(None, [], 0)['code'] == 'spec_invalid'

