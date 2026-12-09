# scenario: run_in_workspace keeps a change the program makes in memory
# inherits: hd=python/honest-mutation/honest-mutation-workspace.hd::run_in_workspace -> feature=specs/features/honest-mutation-workspace.feature::run_in_workspace keeps a change the program makes in memory
"""run_in_workspace keeps a change the program makes in memory."""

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


def probe_workspace_child_keeps_a_change_made_in_memory():
    bad = canonical()
    patch = r"""
import json, sys
import honest_mutation.run as unit
unit.drop_targets = lambda: "patched"
json.dump({"answer": unit.drop_targets()}, open(sys.argv[2], "w"))
"""
    place = r"""
import json, sys, types
sys.modules["postgres_fixture"] = types.ModuleType("postgres_fixture")
import honest_mutation.run as unit
json.dump({"placed": "postgres_fixture" in sys.modules}, open(sys.argv[2], "w"))
"""
    with tempfile.TemporaryDirectory() as tmp:
        check(bad, "patched function", ran(case(tmp), patch)[0], {"answer": "patched"})
    with tempfile.TemporaryDirectory() as tmp:
        check(bad, "placed module", ran(case(tmp), place)[0], {"placed": True})
    return bad
