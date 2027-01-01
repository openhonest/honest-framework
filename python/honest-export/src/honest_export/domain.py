from honest_type import is_fault


def _no_match_export_format(fmt: str) -> dict:
    return {
        'code': 'export_format_invalid',
        'message': f"build_export_package: expected 'csv' or 'pdf', received {fmt!r}",
    }

def validate_export_spec(spec: dict) -> dict:
    unit_slug = str(spec.get('unit_slug') or '').strip()
    scope_slug = str(spec.get('scope_slug') or '').strip()
    date_stamp = str(spec.get('date_stamp') or '').strip()
    fmt = str(spec.get('fmt') or '')
    columns = list(spec.get('columns') or [])
    checks = (
        (not unit_slug, lambda: {'code': 'unit_slug_missing', 'message': 'validate_export_spec: expected non-empty unit_slug'}),
        (not scope_slug, lambda: {'code': 'scope_slug_missing', 'message': 'validate_export_spec: expected non-empty scope_slug'}),
        (len(date_stamp) != 8 or not date_stamp.isdigit(), lambda: {'code': 'date_stamp_invalid', 'message': f"validate_export_spec: expected date_stamp of form YYYYMMDD, received {date_stamp!r}"}),
        (fmt not in ('csv', 'pdf'), lambda: _no_match_export_format(fmt)),
        (not columns, lambda: {'code': 'columns_invalid', 'message': 'validate_export_spec: expected non-empty columns list'}),
        (any(map(lambda c: not (str(c.get('key') or '') and str(c.get('header') or '')), columns)), lambda: {'code': 'columns_invalid', 'message': 'validate_export_spec: each column must have non-empty key and header'}),
    )
    failed = next(filter(lambda p: p[0], checks), None)
    return {True: lambda: failed[1](), False: lambda: {'status': 'valid', 'unit_slug': unit_slug, 'scope_slug': scope_slug, 'date_stamp': date_stamp, 'fmt': fmt, 'filename': f'{unit_slug}-{scope_slug}-{date_stamp}.{fmt}', 'columns': list(map(lambda c: {'key': str(c.get("key") or "").strip(), 'header': str(c.get("header") or "").strip()}, columns))}}[failed is not None]()

def escape_csv_cell(text: str) -> str:
    contains_special = any(map(lambda c: c in ',\n\r"', text))
    return {True: lambda: '"' + text.replace('"', '""') + '"', False: lambda: text}[contains_special]()

def serialize_csv_rows(columns: list[dict], rows: list[dict]) -> dict:
    checked_columns = list(filter(lambda c: bool(str(c.get('header') or '')), columns))
    header_line = ','.join(list(map(lambda c: escape_csv_cell(str(c['header'])), checked_columns)))
    data_lines = list(map(lambda r: ','.join(list(map(lambda c: escape_csv_cell(str(r.get(c.get('key') or '')) or ''), checked_columns))), rows))
    csv_text = '\n'.join([header_line] + data_lines)
    return {True: lambda: {'code': 'columns_invalid', 'message': 'serialize_csv_rows: expected non-empty columns'}, False: lambda: {'csv_text': csv_text, 'row_count': len(rows), 'column_count': len(checked_columns)}}[not checked_columns]()

def build_export_package(spec: dict, rows: list[dict], total_filtered_count: int) -> dict:
    validated = validate_export_spec(spec)
    checks = (
        (is_fault(validated), lambda: validated),
        (total_filtered_count != len(rows), lambda: {'code': 'export_row_count_mismatch', 'message': f"build_export_package: expected total_filtered_count {total_filtered_count} to equal row count {len(rows)}"}),
    )
    failed = next(filter(lambda p: p[0], checks), None)
    fmt = str(validated.get('fmt') or '')
    columns = list(validated.get('columns') or [])
    csv_res = serialize_csv_rows(columns, rows)
    handlers = {
        'csv': lambda: ({True: lambda: csv_res, False: lambda: {'fmt': fmt, 'media_type': 'text/csv; charset=utf-8', 'filename': validated['filename'], 'row_count': len(rows), 'total_filtered_count': total_filtered_count, 'payload': csv_res['csv_text']}})[is_fault(csv_res)](),
        'pdf': lambda: {'fmt': fmt, 'media_type': 'application/pdf', 'filename': validated['filename'], 'row_count': len(rows), 'total_filtered_count': total_filtered_count, 'columns': columns, 'rows': list(rows), 'renderer': 'pdf-renderer'},
    }
    return {True: lambda: failed[1](), False: lambda: handlers[fmt]()}[failed is not None]()
