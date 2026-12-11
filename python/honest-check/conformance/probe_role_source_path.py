# scenario: role_source_path identifies the package and Python module
# inherits: hd=python/honest-check/honest-check-command.hd::role_source_path -> feature=specs/features/honest-check.feature::role_source_path identifies the package and Python module
"""Check package admission and module spelling with inert paths."""

from pathlib import Path
from tempfile import TemporaryDirectory

from honest_check.boundary import role_source_path


def probe_role_source_path():
    with TemporaryDirectory() as scratch:
        root = Path(scratch).resolve()
        package = root / "honest-demo"
        package.mkdir()
        (package / "honest-demo.hd").touch()
        source = package / "src/demo/work.py"
        expected = {"package": str(package), "module": "demo.work", "source": str(source)}
        actual = role_source_path(source)
        initializer = role_source_path(package / "src/demo/__init__.py")["module"]
        detached = root / "outer/unbound/local"
        detached.mkdir(parents=True)
        (root / "outer/__init__.py").touch()
        (detached / "__init__.py").touch()
        fallback = role_source_path(detached / "work.py")
        expected_fallback = {"package": str(detached), "module": "local.work", "source": str(detached / "work.py")}
    if actual != expected or initializer != "demo" or fallback != expected_fallback:
        return [f"package identity: {actual!r}, initializer: {initializer!r}, fallback: {fallback!r}"]
    return []
