"""Honest probe for honest-check's _base_declaration (feature Scenario: _base_declaration).

_base_declaration answers the parsed Declaration of the package declaration when it parses, and NOTHING when it will not parse, so a bad package declaration leaves the door unmarked and the finding standing.
"""
import tempfile
from pathlib import Path


def probe_base_declaration():
    """_base_declaration answers the parsed declaration or NOTHING."""
    try:
        from honest_check.boundary import _base_declaration
        from honest_design import read_hd
    except ImportError as exc:
        return [f"cannot import _base_declaration or the read_hd oracle: {exc}"]
    good = "module demo\n\n  layer domain\n\n  fn greet : (name: str) -> str\n"
    bad = []
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "honest-demo.hd"
        path.write_text(good)
        got = _base_declaration(path)
        if got != read_hd(good)["ok"]["modules"][0]:
            bad.append(f"_base_declaration(valid) -> {got!r}, expected the parsed declaration")
        path.write_text("this is not a module {{{\n")
        got = _base_declaration(path)
        if got is not None:
            bad.append(f"_base_declaration(unparsable) -> {got!r}, expected NOTHING")
    return bad
