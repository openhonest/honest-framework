# scenario: make_workspace copies the pinned package source into a new owned workspace
# inherits: hd=python/honest-mutation/honest-mutation-workspace.hd::make_workspace -> feature=specs/features/honest-mutation-workspace.feature::make_workspace copies the pinned package source into a new owned workspace
"""make_workspace copies the pinned package source into a new owned workspace."""

import hashlib
import json
import os
import pathlib
import shutil
import tempfile

import _workspace as workspace
from _support import SRC, canonical, check
from _workspace import build_tree, child

REPORT = r"""
import json, os, sys
import honest_mutation.run as unit
json.dump({"file": unit.__file__}, open(sys.argv[2], "w"))
"""


def ran(root, script, cwd=None, environment=None):
    return child(root, script, {}, cwd or root, environment or {}, 60)


def case(tmp, files=None):
    root = os.path.realpath(tmp)
    build_tree(root, files or {})
    return root


def probe_workspace_build_tree_copies_the_pinned_source():
    bad = canonical()
    with tempfile.TemporaryDirectory() as tmp:
        root = case(tmp, {"a/b.txt": "x"})
        copy = pathlib.Path(root, ".harness/src/honest_mutation")
        original = {p.name: p.read_bytes() for p in (SRC / "honest_mutation").glob("*.py")}
        check(bad, "bytes", {p.name: p.read_bytes() for p in copy.glob("*.py")}, original)
        pin = pathlib.Path(root, ".harness/pin.json")
        check(bad, "digests", json.loads(pin.read_text()) if pin.exists() else None, {name: hashlib.sha256(data).hexdigest() for name, data in original.items()})
        check(bad, "files", pathlib.Path(root, "a/b.txt").read_text(), "x")
        try:
            build_tree(root, {})
            bad.append("a used workspace was accepted")
        except ValueError:
            pass
    outside = pathlib.Path(os.environ["TMPDIR"]).resolve().parent / "not-a-temporary-workspace"
    outside.mkdir()
    try:
        build_tree(str(outside), {})
        bad.append("a root outside the temporary directory was accepted")
    except ValueError:
        pass
    finally:
        shutil.rmtree(outside)
    return bad
