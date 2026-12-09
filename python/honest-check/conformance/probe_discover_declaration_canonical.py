# scenario: discover_declaration uses the nearest canonical declaration
# inherits: hd=python/honest-check/honest-check.hd::discover_declaration -> feature=specs/features/honest-check.feature::discover_declaration uses the nearest canonical declaration
from pathlib import Path
from tempfile import TemporaryDirectory
from honest_check import discover_declaration
from honest_check.boundary import read_package_evidence, resolve_declaration


def probe_discover_declaration_canonical():

    outer = b"module outer\n\n  layer domain\n"
    inner = b"module inner\n\n  layer domain\n\nmodule second\n\n  layer domain\n"
    cases = (
        ("non-prefixed nearest first module", "e1", inner, "inner"),
        ("prefixed nearest first module", "honest-e1", inner, "inner"),
        ("malformed nearest blocks outer", "bad", b"this is not a module {{{", None),
        ("undecodable nearest blocks outer", "invalid", b"\xff", None),
        ("noncanonical name does not mask outer", "other", None, "outer"),
    )
    failures = []
    with TemporaryDirectory() as directory:
        root = Path(directory)
        package = root / "outer"
        package.mkdir()
        (package / "outer.hd").write_bytes(outer)
        (root / "unrelated.hd").write_bytes(inner)
        for description, name, content, expected in cases:
            node = package / name
            node.mkdir()
            filename = f"{name}.hd" if content is not None else "unrelated.hd"
            (node / filename).write_bytes(content if content is not None else inner)
            try:
                result = discover_declaration(str(node / "check.py"))
            except (OSError, UnicodeDecodeError):
                failures.append(description)
                continue
            if (result["name"] if result is not None else None) != expected:
                failures.append(description)
        if discover_declaration(str(root / "check.py")) is not None:
            failures.append("no canonical declaration")
        if read_package_evidence(str(root / "without_package" / "check.py")) is not None:
            failures.append("package evidence without a canonical declaration")
        dist = root / "python" / "honest-demo"
        src = dist / "src/honest_demo"
        src.mkdir(parents=True)
        (dist / "honest-demo.hd").write_text("module honest-demo\n")
        (dist / "honest-demo-sibling.hd").write_text(
            "# Ownership: this declaration owns python/honest-demo/src/honest_demo/check.py.\n"
            "module honest-demo-sibling\n"
        )
        for raw in (b"[invalid", b"\xff"):
            (dist / "pyproject.toml").write_bytes(raw)
            result = resolve_declaration(str(src / "check.py"))
            if result["fault"] or result["declaration"]["name"] != "honest-demo-sibling":
                failures.append(f"unreadable metadata lost the explicit owner: {result!r}")
        ownership = '# Ownership: this declaration owns python/honest-demo/src/honest_demo/check.py.\n'
        sibling = dist / "honest-demo-sibling.hd"
        second = dist / "honest-demo-second.hd"
        second.write_text(ownership + "module honest-demo-second\n")
        result = resolve_declaration(str(src / "check.py"))
        expected = "conflicting declarations own this file: honest-demo-second.hd, honest-demo-sibling.hd"
        if result != {"declaration": None, "fault": expected}:
            failures.append(f"conflicting owners were not reported exactly: {result!r}")
        second.unlink()
        sibling.write_text("module honest-demo-sibling\n")
        result = resolve_declaration(str(src / "check.py"))
        if set(result) != {"declaration", "fault"} or result["fault"] or result["declaration"]["primary"]["name"] != "honest-demo":
            failures.append(f"unclaimed file did not get canonical package evidence: {result!r}")
        sibling.write_text(ownership + "module honest-demo-sibling\n")
        manifest = dist / "pyproject.toml"
        conflict = '[[tool.honest-check.role-owners]]\nsource = "src/honest_demo/check.py"\ndefinition = "read"\nowner = "honest-demo.hd::read"\n'
        manifest.write_text(conflict)
        result = resolve_declaration(str(src / "check.py"))
        if result["declaration"] is not None or "names another declaration" not in (result["fault"] or ""):
            failures.append(f"contradictory manifest did not refuse ownership: {result!r}")
        for row in (conflict.replace('source = "src/honest_demo/check.py"\n', ""), conflict.replace('owner = "honest-demo.hd::read"\n', ""), conflict.replace("src/honest_demo/check.py", "src/honest_demo/other.py")):
            manifest.write_text(row)
            result = resolve_declaration(str(src / "check.py"))
            if result["fault"] or result["declaration"]["name"] != "honest-demo-sibling":
                failures.append(f"nonmatching or incomplete metadata displaced valid sibling ownership: {result!r}")
        manifest.unlink()
        linked_metadata = root / "outside-package.toml"
        linked_metadata.write_text(conflict)
        manifest.symlink_to(linked_metadata)
        result = resolve_declaration(str(src / "check.py"))
        if result["fault"] or result["declaration"]["name"] != "honest-demo-sibling":
            failures.append(f"symlinked metadata displaced the explicit owner: {result!r}")
    return failures
