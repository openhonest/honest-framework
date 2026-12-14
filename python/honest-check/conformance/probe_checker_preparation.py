from pathlib import Path
from tempfile import TemporaryDirectory

from honest_check.boundary import (
    _inventory_plan,
    _package_metadata,
    discover_files,
    read_command_config,
    read_seam_inventory,
)
from honest_check.seams import check_seams, run_seam_rules
from honest_design import read_hd


def probe_checker_preparation():
    with TemporaryDirectory() as tmp:
        package = Path(tmp).resolve() / "honest-demo"
        package.mkdir()
        assert discover_files([package / "missing.py"], []) == []
        invalid = read_seam_inventory(["bad\x00path"])
        assert invalid["problem"].startswith("cannot read seam inventory: ")
        config = package / "pyproject.toml"
        assert _package_metadata(package) == {}
        config.write_bytes(b"\xff")
        assert _package_metadata(package) == {}
        config.write_text("[invalid")
        assert _package_metadata(package) == {}
        config.write_text('[project]\nname = "demo"\ndependencies = ["a_B>=2"]\n')
        assert read_command_config(str(config)) == {
            "directory": str(package), "data": {"project": {"name": "demo", "dependencies": ["a_B>=2"]}},
        }
        primary = package / "honest-demo.hd"
        primary.write_text("module demo\n")
        src = package / "demo.py"
        sibling = package / "honest-extra.hd"
        assert _inventory_plan({}) == {"files": [], "affected": set()}
        assert _inventory_plan({src: [primary, sibling]}) == {
            "files": [config, primary, sibling], "affected": {"honest-demo"},
        }
        inventory = read_seam_inventory([src])
        assert inventory["in_scope"] == ["demo"]
        assert inventory["manifest_deps"] == {"demo": ["a-b"]}
        assert inventory["dist_roots"] == {str(package)}
        primary.write_text("module :\n")
        later = package.parent / "honest-z"
        later.mkdir()
        (later / "honest-z.hd").write_text("module z\n")
        (later / "pyproject.toml").write_text("[invalid")
        assert read_seam_inventory([src])["problem"].startswith(f"unreadable declaration {primary}:")
    declarations = {
        name: read_hd(f'module {name}\n  fn call : () -> bool side_effect reads "{other}"\n')["ok"]["modules"][0]
        for name, other in [("one", "two"), ("two", "one")]
    }
    paths = {"one": "a", "two": "b"}
    for scope, expected in [([], ["a", "b"]), (["two"], ["b"])]:
        args = declarations, paths, {}, set(), scope
        base = run_seam_rules(*args)
        gate = check_seams(*args)
        assert gate[:len(base)] == base
        assert [d["source_location"] for d in gate[len(base):]] == expected
        assert all(d["rule_id"] == "HC-REF008" for d in gate[len(base):])
        expected_messages = {
            "a": "call names two without a door. Name the specific two.function.",
            "b": "call names one without a door. Name the specific one.function.",
        }
        assert [d["message"] for d in gate[len(base):]] == [expected_messages[path] for path in expected]
    return []
