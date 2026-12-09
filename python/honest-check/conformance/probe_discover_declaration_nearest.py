# scenario: discover_declaration
# inherits: hd=python/honest-check/honest-check-command.hd::discover_declaration -> feature=specs/features/honest-check.feature::discover_declaration
from itertools import compress
from pathlib import Path
from tempfile import TemporaryDirectory

from honest_check.boundary import discover_declaration
from honest_design import read_hd

_OUTER = "module honest-outer\n  layer correctness\n"
_INNER = "module honest-inner\n  layer correctness\n"
_WORKSPACE = "module workspace\n  layer correctness\n"
_SOURCE = b"pass\n"

_CASES = (
    (
        "nearest matching package",
        "honest-outer/honest-inner/src/example.py",
        {
            "honest-outer/honest-outer.hd": _OUTER,
            "honest-outer/honest-inner/honest-inner.hd": _INNER,
        },
        _INNER,
    ),
    (
        "nested honest directory missing its own HD",
        "honest-outer/honest-inner/src/example.py",
        {
            "honest-outer/honest-outer.hd": _OUTER,
            "honest-outer/honest-inner/honest-outer.hd": _OUTER,
        },
        _OUTER,
    ),
    (
        "ordinary outer directory with matching basename governs (conflict, see HANDOFF)",
        "workspace/honest-inner/src/example.py",
        {"workspace/workspace.hd": _WORKSPACE},
        _WORKSPACE,  # 923ae63 expected None; 682f785 (4 Dec, spec 2.1.2) governs by any directory's X/X.hd. Conflict recorded in HANDOFF.md.
    ),
    (
        "no declaration",
        "honest-inner/src/example.py",
        {},
        None,
    ),
    (
        "unparseable governing declaration",
        "honest-outer/honest-inner/src/example.py",
        {
            "honest-outer/honest-outer.hd": _OUTER,
            "honest-outer/honest-inner/honest-inner.hd": "module {",
        },
        None,
    ),
)


def probe_discover_declaration_nearest() -> list[str]:
    """Only the nearest enclosing conventional package supplies declaration evidence."""
    declarations = {
        _OUTER: read_hd(_OUTER)["ok"]["modules"][0],
        _INNER: read_hd(_INNER)["ok"]["modules"][0],
        _WORKSPACE: read_hd(_WORKSPACE)["ok"]["modules"][0],
        None: None,
    }
    messages = []
    mismatches = []
    with TemporaryDirectory() as directory:
        for index, (label, source_name, files, expected) in enumerate(_CASES):
            root = Path(directory) / str(index)
            source = root / source_name
            source.parent.mkdir(parents=True)
            source.write_bytes(_SOURCE)
            for name, content in files.items():
                (root / name).write_text(content, encoding="utf-8")
            actual = discover_declaration(str(source))
            messages.append(f"discover_declaration ({label}) returned unexpected evidence")
            mismatches.append(actual != declarations[expected])
    return list(compress(messages, mismatches))
