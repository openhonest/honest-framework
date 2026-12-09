# scenario: resolve_declaration composes sibling ownership, role-owners and the nearest declaration
# inherits: hd=python/honest-check/honest-check-command.hd::resolve_declaration -> feature=specs/features/honest-check.feature::resolve_declaration composes sibling ownership, role-owners and the nearest declaration -> test=python/honest-check/conformance/probe_resolve_declaration_composition.py::probe_resolve_declaration_composition
from pathlib import Path
from tempfile import TemporaryDirectory

from honest_check.boundary import resolve_declaration

_PRIMARY = "module honest-pkg\n  layer correctness\n"
_SIBLING = "module honest-pkg-door\n  layer correctness\n"
_OTHER = "module honest-pkg-other\n  layer correctness\n"
_ROW = '[[tool.honest-check.role-owners]]\nsource = "src/a.py"\ndefinition = "read"\nowner = "{owner}::read"\n'


def _package(root, siblings, metadata):
    package = root / "python" / "honest-pkg"
    (package / "src").mkdir(parents=True)
    (package / "src" / "a.py").write_text("def read():\n    pass\n")
    (package / "honest-pkg.hd").write_text(_PRIMARY)
    for name, text in siblings.items():
        (package / name).write_text(text)
    (package / "pyproject.toml").write_text(metadata)
    return package / "src" / "a.py"


def _name(result):
    evidence = result["declaration"]
    declaration = None if evidence is None else evidence.get("primary", evidence)
    return None if declaration is None else declaration["name"]


def probe_resolve_declaration_composition() -> list[str]:
    owned = "# Ownership: this declaration owns python/honest-pkg/src/a.py\n" + _SIBLING
    cases = (
        ("ownership with no mapping", {"honest-pkg-door.hd": owned}, "", None, "honest-pkg-door"),
        ("ownership agreeing with the mapping", {"honest-pkg-door.hd": owned}, _ROW.format(owner="honest-pkg-door.hd"), None, "honest-pkg-door"),
        ("ownership disagreeing with the mapping", {"honest-pkg-door.hd": owned, "honest-pkg-other.hd": _OTHER}, _ROW.format(owner="honest-pkg-other.hd"), "role-owners", None),
        ("no ownership uses the primary", {"honest-pkg-other.hd": _OTHER}, "", None, "honest-pkg"),
    )
    failures = []
    for label, siblings, metadata, fault_word, expected in cases:
        with TemporaryDirectory() as directory:
            source = _package(Path(directory), siblings, metadata)
            result = resolve_declaration(str(source))
            fault = result["fault"]
            faulted_right = (fault is None) if fault_word is None else (fault is not None and fault_word in fault)
            if not faulted_right or _name(result) != expected:
                failures.append(f"{label}: fault {fault!r}, declaration {_name(result)!r}, expected {expected!r}")
    with TemporaryDirectory() as directory:
        workspace = Path(directory) / "workspace"
        (workspace / "honest-inner" / "src").mkdir(parents=True)
        (workspace / "workspace.hd").write_text("module workspace\n  layer correctness\n")
        result = resolve_declaration(str(workspace / "honest-inner" / "src" / "x.py"))
        if result["fault"] is not None or _name(result) != "workspace":
            failures.append(f"workspace/workspace.hd governs when nothing nearer does: fault {result['fault']!r}, declaration {_name(result)!r}")
    return failures
