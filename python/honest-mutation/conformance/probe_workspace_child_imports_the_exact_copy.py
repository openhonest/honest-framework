# scenario: run_in_workspace proves that the second interpreter imported the exact copy
# inherits: hd=python/honest-mutation/honest-mutation-workspace.hd::run_in_workspace -> feature=specs/features/honest-mutation-workspace.feature::run_in_workspace proves that the second interpreter imported the exact copy
"""run_in_workspace proves that the second interpreter imported the exact copy."""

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


def probe_workspace_child_imports_the_exact_copy():
    bad = canonical()
    with tempfile.TemporaryDirectory() as tmp:
        root = case(tmp)
        seen, done = ran(root, REPORT)
        check(bad, "the file in the copy", seen, {"file": f"{root}/.harness/src/honest_mutation/run.py"})
    return bad
