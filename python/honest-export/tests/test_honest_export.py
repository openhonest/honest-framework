from honest_export.domain import _no_match_export_format, validate_export_spec, escape_csv_cell, serialize_csv_rows, build_export_package


def test_no_match_export_format_unknown():
    res = _no_match_export_format('xlsx')
    assert res['code'] == 'export_format_invalid'
    assert 'message' in res and bool(res['message'])
    assert 'xlsx' in res['message']

def test_validate_export_spec_happy():
    spec = {'unit_slug': 'u-1', 'scope_slug': 's-1', 'date_stamp': '20230401', 'fmt': 'csv', 'columns': [{'key': 'col-1', 'header': 'H-1'}]}
    res = validate_export_spec(spec)
    assert res['status'] == 'valid'
    assert res['filename'] == 'u-1-s-1-20230401.csv'
    assert res['columns'] == [{'key': 'col-1', 'header': 'H-1'}]

def test_validate_export_spec_fault():
    assert validate_export_spec({'unit_slug': '', 'scope_slug': 's-1', 'date_stamp': '20230401', 'fmt': 'csv', 'columns': []})['code'] == 'unit_slug_missing'
    assert validate_export_spec({'unit_slug': 'u-1', 'scope_slug': '', 'date_stamp': '20230401', 'fmt': 'csv', 'columns': []})['code'] == 'scope_slug_missing'
    assert validate_export_spec({'unit_slug': 'u-1', 'scope_slug': 's-1', 'date_stamp': 'invalid-date', 'fmt': 'csv', 'columns': []})['code'] == 'date_stamp_invalid'
    bad = validate_export_spec({'unit_slug': 'u-1', 'scope_slug': 's-1', 'date_stamp': '20230401', 'fmt': 'zip', 'columns': []})
    assert bad['code'] == 'export_format_invalid'
    assert 'build_export_package' in bad['message']
    assert 'zip' in bad['message']
    assert validate_export_spec({'unit_slug': 'u-1', 'scope_slug': 's-1', 'date_stamp': '20230401', 'fmt': 'csv', 'columns': [{'key': '', 'header': 'H-1'}]})['code'] == 'columns_invalid'

def test_escape_csv_cell_unquoted():
    assert escape_csv_cell("simple") == "simple"

def test_escape_csv_cell_quotes_doubled():
    assert escape_csv_cell('has "quote"') == '"has ""quote"""'

def test_escape_csv_cell_special_chars_wrapped():
    assert escape_csv_cell("has,comma\nnewline\rreturn") == '"has,comma\nnewline\rreturn"'

def test_serialize_csv_rows_happy():
    cols = [{'key': 'tag', 'header': 'Tag'}, {'key': 'note', 'header': 'Note'}]
    rows = [{'tag': 'A', 'note': 'First\nLine'}, {'tag': 'B', 'note': None}]
    res = serialize_csv_rows(cols, rows)
    assert 'Tag,Note' in res['csv_text']
    assert 'A,"First\nLine"' in res['csv_text']
    assert 'B,' in res['csv_text']
    assert res['row_count'] == 2
    assert res['column_count'] == 2

def test_serialize_csv_rows_fault():
    # Test with empty columns
    cols = []
    rows = [{'tag': 'A', 'note': 'First\nLine'}, {'tag': 'B', 'note': None}]
    res = serialize_csv_rows(cols, rows)
    assert res['code'] == 'columns_invalid'
    assert 'message' in res and bool(res['message'])

def test_build_export_package_happy():
    spec = {'unit_slug': 'u', 'scope_slug': 's', 'date_stamp': '20230401', 'fmt': 'csv', 'columns': [{'key': 'id', 'header': 'ID'}]}
    rows = [{'id': 1}, {'id': 2}]
    res = build_export_package(spec, rows, 2)
    assert res['fmt'] == 'csv'
    assert res['media_type'] == 'text/csv; charset=utf-8'
    assert res['filename'] == 'u-s-20230401.csv'
    assert res['row_count'] == 2
    assert res['total_filtered_count'] == 2
    assert res['payload'] == 'ID\n1\n2'

def test_build_export_package_fault():
    spec = {'unit_slug': '', 'scope_slug': 's', 'date_stamp': '20230401', 'fmt': 'csv', 'columns': [{'key': 'id', 'header': 'ID'}]}
    rows = [{'id': 1}, {'id': 2}]
    res = build_export_package(spec, rows, 2)
    assert res['code'] == 'unit_slug_missing'
    assert 'message' in res and bool(res['message'])

def test_validate_export_spec_mut_r1_boundaries_and_faults():
    assert validate_export_spec({'unit_slug': 'x', 'scope_slug': 'y', 'date_stamp': '20230401', 'fmt': 'csv', 'columns': [{'key': "sku", 'header': "SKU"}]})['status'] == 'valid'
    assert validate_export_spec({'unit_slug': '', 'scope_slug': 'y', 'date_stamp': '20230401', 'fmt': 'csv', 'columns': [{'key': "sku", 'header': "SKU"}]})['code'] == 'unit_slug_missing'
    assert validate_export_spec({'unit_slug': 'x', 'scope_slug': '', 'date_stamp': '20230401', 'fmt': 'csv', 'columns': [{'key': "sku", 'header': "SKU"}]})['code'] == 'scope_slug_missing'
    assert validate_export_spec({'unit_slug': 'x', 'scope_slug': 'y', 'date_stamp': '202304', 'fmt': 'csv', 'columns': [{'key': "sku", 'header': "SKU"}]})['code'] == 'date_stamp_invalid'
    bad = validate_export_spec({'unit_slug': 'x', 'scope_slug': 'y', 'date_stamp': '20230401', 'fmt': 'mystery', 'columns': [{'key': "sku", 'header': "SKU"}]})
    assert bad['code'] == 'export_format_invalid'
    assert 'mystery' in bad['message']
    assert validate_export_spec({'unit_slug': 'x', 'scope_slug': 'y', 'date_stamp': '20230401', 'fmt': 'csv', 'columns': []})['code'] == 'columns_invalid'
    assert validate_export_spec({'unit_slug': 'x', 'scope_slug': 'y', 'date_stamp': '20230401', 'fmt': 'csv', 'columns': [{'key': "", 'header': "SKU"}, {'key': "sku", 'header': ""}]})['code'] == 'columns_invalid'

def test_validate_export_spec_mut_r1_optional_and_whitespace():
    ok = validate_export_spec({'unit_slug': " ops ", 'scope_slug': " fin ", 'date_stamp': '20230401', 'fmt': 'csv', 'columns': [{'key': "sku", 'header': "SKU"}]})
    assert ok['unit_slug'] == 'ops'
    assert ok['scope_slug'] == 'fin'
    missing = validate_export_spec({'unit_slug': "ops", 'date_stamp': '20230401', 'fmt': 'csv', 'columns': [{'key': "sku", 'header': "SKU"}]})
    assert missing['code'] == 'scope_slug_missing'
