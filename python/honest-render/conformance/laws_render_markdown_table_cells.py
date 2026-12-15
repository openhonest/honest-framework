from honest_render import render_markdown


def probe_render_markdown_table_cells():
    view = {
        "module_name": "cells",
        "sections": [
            {"kind": "types", "heading": "Types", "lines": [],
             "rows": [["Type", "Field", "Type"], ["Record", "value", "str | int"]]},
            {"kind": "dispatches", "heading": "Dispatches", "lines": [],
             "rows": [["Dispatch", "Key", "Target"], ["lookup", r"a\|b", "check"]]},
        ],
    }
    document = render_markdown(view)
    expected_rows = (r"| Record | value | str \| int |", r"| lookup | a\\\|b | check |")
    return [f"expected a single escaped cell in row {row!r}" for row in expected_rows
            if row not in document.splitlines()]
