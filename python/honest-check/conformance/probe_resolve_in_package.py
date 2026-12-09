"""Honest probe for honest-check's _resolve_in_package (feature Scenario: _resolve_in_package).

_resolve_in_package decides one file's declaration from the package folder: the sibling that owns the exact file, else the package declaration, and a fault for two owners or a malformed sibling Ownership line.
"""
import tempfile
from pathlib import Path

_HD = "module {name}\n\n  layer domain\n\n  fn greet : (name: str) -> str\n"


def _write(folder, name, own):
    head = f"# Ownership: this declaration owns {own}\n" if own else ""
    (folder / f"{name}.hd").write_text(head + _HD.format(name=name))


def probe_resolve_in_package():
    """_resolve_in_package answers {declaration, fault} by exact ownership."""
    try:
        from honest_check.boundary import _resolve_in_package
    except ImportError as exc:
        return [f"cannot import _resolve_in_package: {exc}"]
    bad = []
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp).resolve()
        folder = root / "python" / "honest-demo"
        (folder / "src").mkdir(parents=True)
        mine, other = folder / "src" / "a.py", folder / "src" / "b.py"
        mine.write_text(""); other.write_text("")
        base = folder / "honest-demo.hd"
        _write(folder, "honest-demo", None)
        got = _resolve_in_package(mine, base)
        if got["fault"] is not None or got["declaration"].get("primary", got["declaration"])["name"] != "honest-demo":  # split-role evidence carries the package declaration as primary
            bad.append(f"no owner -> {got!r}, expected the package declaration and no fault")
        _write(folder, "honest-demo-a", "python/honest-demo/src/a.py.")
        got = _resolve_in_package(mine, base)
        if got["fault"] is not None or got["declaration"]["name"] != "honest-demo-a":
            bad.append(f"one sibling owner -> {got!r}, expected honest-demo-a and no fault")
        got = _resolve_in_package(other, base)
        if got["fault"] is not None or got["declaration"].get("primary", got["declaration"])["name"] != "honest-demo":  # split-role evidence carries the package declaration as primary
            bad.append(f"owner of another file -> {got!r}, expected the package declaration")
        _write(folder, "honest-demo-z", "python/honest-demo/src/a.py.")
        got = _resolve_in_package(mine, base)
        if got["declaration"] is not None or "conflicting" not in str(got["fault"]):
            bad.append(f"two owners -> {got!r}, expected no declaration and a conflict fault")
        (folder / "honest-demo-z.hd").write_text("# Ownership: this declaration owns\n" + _HD.format(name="honest-demo-z"))
        got = _resolve_in_package(other, base)
        if got["declaration"] is not None or "malformed" not in str(got["fault"]):
            bad.append(f"malformed sibling -> {got!r}, expected no declaration and a malformed fault")
    return bad
