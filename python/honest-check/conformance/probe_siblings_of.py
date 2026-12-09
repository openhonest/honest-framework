"""Honest probe for honest-check's _siblings_of (feature Scenario: _siblings_of).

_siblings_of lists the other .hd files in the folder of the package declaration, sorted, and never the package declaration itself nor a file that is not .hd nor a file in a subfolder.
"""
import tempfile
from pathlib import Path


def probe_siblings_of():
    """_siblings_of answers the sorted other .hd files of the package folder."""
    try:
        from honest_check.boundary import _siblings_of
    except ImportError as exc:
        return [f"cannot import _siblings_of: {exc}"]
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp) / "honest-demo"
        (folder / "sub").mkdir(parents=True)
        for name in ("honest-demo.hd", "honest-demo-z.hd", "honest-demo-a.hd", "notes.txt"):
            (folder / name).write_text("x")
        (folder / "sub" / "honest-demo-deep.hd").write_text("x")
        got = _siblings_of(folder / "honest-demo.hd")
        expect = [folder / "honest-demo-a.hd", folder / "honest-demo-z.hd"]
        return [] if got == expect else [f"_siblings_of -> {got!r}, expected {expect!r}"]
