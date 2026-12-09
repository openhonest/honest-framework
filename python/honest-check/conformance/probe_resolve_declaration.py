"""Honest probe for honest-check's resolve_declaration (feature Scenario: resolve_declaration).

resolve_declaration answers {declaration, fault} for a source path: no declaration and no fault when no honest-* package folder with its declaration encloses the path, otherwise the choice made inside that package.
"""
import tempfile
from pathlib import Path


def probe_resolve_declaration():
    """resolve_declaration finds the package, then decides inside it."""
    try:
        from honest_check.boundary import resolve_declaration
    except ImportError as exc:
        return [f"cannot import resolve_declaration: {exc}"]
    bad = []
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp).resolve()
        orphan = root / "loose" / "a.py"
        orphan.parent.mkdir(parents=True)
        orphan.write_text("")
        got = resolve_declaration(str(orphan))
        if got != {"declaration": None, "fault": None}:
            bad.append(f"resolve_declaration(no package) -> {got!r}, expected no declaration and no fault")
        folder = root / "python" / "honest-demo"
        (folder / "src").mkdir(parents=True)
        source = folder / "src" / "a.py"
        source.write_text("")
        (folder / "honest-demo.hd").write_text("module honest-demo\n\n  layer domain\n\n  fn greet : (name: str) -> str\n")
        got = resolve_declaration(str(source))
        if got["fault"] is not None or got["declaration"] is None or got["declaration"]["name"] != "honest-demo":
            bad.append(f"resolve_declaration(inside package) -> {got!r}, expected the package declaration")
        (folder / "honest-demo-sibling.hd").write_text(
            "# Ownership: this declaration owns\nmodule honest-demo-sibling\n"
        )
        got = resolve_declaration(str(source))
        expected = {
            "declaration": None,
            "fault": "honest-demo-sibling.hd has a malformed Ownership line: it names no file after 'owns'",
        }
        if got != expected:
            bad.append(f"resolve_declaration(malformed sibling) -> {got!r}, expected {expected!r}")
        (folder / "honest-demo-sibling.hd").unlink()
        (folder / "honest-demo.hd").write_text(
            "# Ownership: this declaration owns\nmodule honest-demo\n"
        )
        got = resolve_declaration(str(source))
        if got["fault"] is not None or got["declaration"]["name"] != "honest-demo":
            bad.append(f"resolve_declaration(primary comment) -> {got!r}, expected the legacy package")
    return bad
