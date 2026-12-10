# scenario: read_ir passes honest-design's tagged fault through unchanged
# inherits: hd=python/honest-render/honest-render.hd::read_ir -> feature=specs/features/honest-render.feature::read_ir passes honest-design's tagged fault through unchanged
import pathlib
import tempfile

from honest_design import read_hd
from honest_render import read_ir, render_file

_MALFORMED = "module m\n  fn fn fn\n"
_VALID = "module m\n  layer foundation\n"


def probe_read_ir_design_fault_tagged():
    expected = read_hd(_MALFORMED)["err"]
    with tempfile.TemporaryDirectory() as folder:
        source = pathlib.Path(folder, "m.hd")
        source.write_text(_MALFORMED, encoding="utf-8")
        output = pathlib.Path(folder, "m.md")
        rendered = render_file({"hd_path": str(source), "output": {"path": str(output)}})
        wrote = output.exists()
        source.write_text(_VALID, encoding="utf-8")
        render_file({"hd_path": str(source), "output": {"path": str(output)}})
        valid_wrote = output.exists()
    read = read_ir(_MALFORMED)
    checks = (
        ("read_ir passes the fault through", read == expected),
        ("read_ir fault tagged", read.get("is_err") is True),
        ("render_file returns the fault", rendered == expected),
        ("render_file wrote nothing", not wrote),
        ("the same request writes a valid source", valid_wrote),
    )
    return [label for label, _ in filter(lambda check: not check[1], checks)]
