from collections.abc import Mapping, Sequence
from honest_type import is_fault

export_formats = frozenset(('csv', 'pdf'))

_is_mapping = lambda value: isinstance(value, Mapping)
_is_nonempty_str = lambda value: isinstance(value, str) and len(value.strip()) > 0
_is_int = lambda value: isinstance(value, int) and not isinstance(value, bool)
_is_list_like = lambda value: isinstance(value, Sequence) and not isinstance(value, (str, bytes, bytearray))

def _fault(code: str, message: str) -> dict:
    return {"is_err": True, "code": code, "message": message}

def _no_match_export_format(fmt: any) -> dict:
    return _fault("export_format_invalid", f"build_export_package: expected fmt in {sorted(export_formats)!r}, received {fmt!r}")

def validate_export_spec(spec: any) -> dict:
    d = {True: lambda: spec, False: lambda: {}}[_is_mapping(spec)]()
    us = d.get("unit_slug") or ""
    ss = d.get("scope_slug") or ""
    ds = d.get("date_stamp") or ""
    fmt = d.get("fmt") or ""
    cols = list(d.get("columns") or [])
    checks = (
        (not _is_mapping(spec), lambda: _fault("spec_invalid", "validate_export_spec: expected mapping spec")),
        (is_fault(spec), lambda: spec),
        ((not _is_nonempty_str(us)), lambda: _fault("unit_slug_missing", "validate_export_spec: unit_slug must be non-empty")),
        ((not _is_nonempty_str(ss)), lambda: _fault("scope_slug_missing", "validate_export_spec: scope_slug must be non-empty")),
        ((len(ds) != 8) or (not ds.isdigit()), lambda: _fault("date_stamp_invalid", f"validate_export_spec: date_stamp must be YYYYMMDD, received {ds!r}")),
        ((fmt not in export_formats), lambda: _no_match_export_format(fmt)),
        ((not _is_list_like(cols)) or (len(cols) == 0) or any(map(lambda c: (not _is_mapping(c)) or (not _is_nonempty_str(c.get("key"))) or (not _is_nonempty_str(c.get("header"))), cols)), lambda: _fault("columns_invalid", "validate_export_spec: columns must be non-empty list of {key: str, header: str}")),
    )
    failed = next(filter(lambda p: p[0], checks), None)
    return {
        True: lambda: failed[1](),
        False: lambda: {"status": "valid", "unit_slug": us, "scope_slug": ss, "date_stamp": ds, "fmt": fmt, "filename": f"{us}-{ss}-{ds}.{fmt}", "columns": list(map(lambda c: {"key": c["key"].strip(), "header": c["header"].strip()}, cols))},
    }[failed is not None]()

def escape_csv_cell(text: any) -> str:
    raw = {True: lambda: "", False: lambda: str(text)}[text is None]()
    special = any(map(lambda ch: ch in ',\n\r"', raw))
    return {True: lambda: '"' + raw.replace('"', '""') + '"', False: lambda: raw}[special]()

def serialize_csv_rows(columns: any, rows: any) -> dict:
    checks = (
        ((not _is_list_like(columns)) or (len(columns) == 0) or any(map(lambda c: (not _is_mapping(c)) or (not _is_nonempty_str(c.get("header"))), columns)), lambda: _fault("columns_invalid", "serialize_csv_rows: expected non-empty list of {header: str}")),
        ((not _is_list_like(rows)) or any(map(lambda r: not _is_mapping(r), rows)), lambda: _fault("rows_invalid", "serialize_csv_rows: expected list of row mappings")),
    )
    failed = next(filter(lambda p: p[0], checks), None)
    return {
        True: lambda: failed[1](),
        False: lambda: {
            "csv_text": "\n".join(
                [
                    ",".join(map(lambda c: escape_csv_cell(c["header"]), columns)),
                    *list(map(lambda r: ",".join(map(lambda c: escape_csv_cell(r.get(c.get("key") or "")), columns)), rows)),
                ]
            ),
            "row_count": len(rows),
            "column_count": len(columns),
        },
    }[failed is not None]()

def _package_csv(validated: dict, rows: list[dict], total_filtered_count: int) -> dict:
    csv_res = serialize_csv_rows(validated["columns"], rows)
    return {True: lambda: csv_res, False: lambda: {"fmt": "csv", "media_type": "text/csv; charset=utf-8", "filename": validated["filename"], "row_count": len(rows), "total_filtered_count": total_filtered_count, "payload": csv_res["csv_text"]}}[is_fault(csv_res)]()

def _package_format(validated: dict, rows: list[dict], total_filtered_count: int) -> dict:
    HANDLERS = {"csv": lambda: _package_csv(validated, rows, total_filtered_count), "pdf": lambda: {"fmt": "pdf", "media_type": "application/pdf", "filename": validated["filename"], "row_count": len(rows), "total_filtered_count": total_filtered_count, "columns": validated["columns"], "rows": list(rows), "renderer": "pdf-renderer"}}
    return {True: lambda: HANDLERS[validated["fmt"]](), False: lambda: _no_match_export_format(validated["fmt"])()}[validated["fmt"] in HANDLERS]()

def build_export_package(spec: any, rows: any, total_filtered_count: any) -> dict:
    validated = validate_export_spec(spec)
    safe_rows = {True: lambda: list(rows), False: lambda: []}[_is_list_like(rows)]()
    checks = (
        (is_fault(validated), lambda: validated),
        (not _is_list_like(rows), lambda: _fault("rows_invalid", "build_export_package: expected list rows")),
        (_is_list_like(rows) and (not _is_int(total_filtered_count) or total_filtered_count != len(safe_rows)), lambda: _fault("export_row_count_mismatch", "build_export_package: total_filtered_count mismatch")),
    )
    failed = next(filter(lambda p: p[0], checks), None)
    return {True: lambda: failed[1](), False: lambda: _package_format(validated, safe_rows, total_filtered_count)}[failed is not None]()
