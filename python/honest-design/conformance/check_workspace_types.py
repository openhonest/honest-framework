"""Exercise the explicit workspace command with inert manifests and declarations."""

import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory


HOST = Path(__file__).resolve().parents[2] / "check-workspace-types.py"


def declaration(root, folder, name, dependencies, body):
    directory = root / f"honest-{folder}"
    directory.mkdir(exist_ok=True)
    manifest = '[project]\nname = "honest-' + folder + '"\ndependencies = ' + json.dumps(dependencies)
    (directory / "pyproject.toml").write_text(manifest, encoding="utf-8")
    (directory / f"honest-{name}.hd").write_text(body, encoding="utf-8")


def invoke(root):
    return subprocess.run([sys.executable, str(HOST), str(root)], capture_output=True, text=True, check=False)


def run():
    with TemporaryDirectory() as directory:
        root = Path(directory)
        missing = invoke(root)
        assert missing.returncode == 2 and not missing.stdout and "no declarations" in missing.stderr
        declaration(root, "reader", "reader", ["honest-supplier>=1", "HONEST.Other"],
                    'module reader\n  fn read : () -> Item | Shared | Lost | External | NOTHING\n'
                    '  type External = foreign "boundary"\n')
        declaration(root, "reader", "sibling", ["honest-supplier>=1", "HONEST.Other"],
                    "module sibling\n  type Item = str\n")
        declaration(root, "supplier", "supplier", ["honest-unrelated"],
                    "module duplicate\n  type Shared = str\n")
        declaration(root, "other", "other", [],
                    "module duplicate\n  type Shared = str\n")
        declaration(root, "unrelated", "unrelated", [],
                    "module unrelated\n  type Shared = str\n  type Lost = str\n")
        result = invoke(root)
        assert result.returncode == 1 and not result.stderr, result
        report = json.loads(result.stdout)
        reader = "honest-reader/honest-reader.hd#1"
        resolved = {r["name"]: r["sources"] for r in report["resolved"] if r["referrer_id"] == reader}
        assert resolved["Item"] == ["honest-reader/honest-sibling.hd#1"]
        assert resolved["External"] == ["foreign"] and resolved["NOTHING"] == ["absence"]
        unresolved, = report["unresolved"]
        assert unresolved["name"] == "Shared" and unresolved["reason"] == "ambiguous_owner"
        assert unresolved["candidate_owners"] == [
            "honest-other/honest-other.hd#1", "honest-supplier/honest-supplier.hd#1",
        ]
        unknown, = report["unknown"]
        assert unknown["name"] == "Lost" and unknown["referrer_id"] == reader
        (root / "honest-reader/honest-reader.hd").write_text("module reader\n  type\n", encoding="utf-8")
        invalid = invoke(root)
        assert invalid.returncode == 2 and not invalid.stdout and "honest-reader.hd" in invalid.stderr
    print("Workspace host controls passed")
    return 0


if __name__ == "__main__":
    sys.exit(run())
