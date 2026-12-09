# scenario: run_in_workspace leaks nothing from one case to the next
# inherits: hd=python/honest-mutation/honest-mutation-workspace.hd::run_in_workspace -> feature=specs/features/honest-mutation-workspace.feature::run_in_workspace leaks nothing from one case to the next
"""run_in_workspace leaks nothing from one case to the next."""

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


def probe_workspace_child_leaks_nothing_between_cases():
    bad = canonical()
    leave = r"""
import json, os, sys, tempfile
import honest_mutation.run as unit
os.environ["LEFT_BEHIND"] = "1"
unit.left_behind = True
open("left.txt", "w").write("x")
open(os.path.join(tempfile.gettempdir(), "left.tmp"), "w").write("x")
json.dump({"first": True}, open(sys.argv[2], "w"))
"""
    look = r"""
import json, os, sys, tempfile
import honest_mutation.run as unit
json.dump({"environment": "LEFT_BEHIND" in os.environ, "patched": hasattr(unit, "left_behind"), "file": os.path.exists("left.txt"), "temporary": os.path.exists(os.path.join(tempfile.gettempdir(), "left.tmp"))}, open(sys.argv[2], "w"))
"""
    with tempfile.TemporaryDirectory() as one, tempfile.TemporaryDirectory() as two:
        first, second = case(one), case(two)
        check(bad, "first", ran(first, leave)[0], {"first": True})
        check(bad, "second sees nothing", ran(second, look)[0], {"environment": False, "patched": False, "file": False, "temporary": False})
        seen, done = ran(first, "import honest_mutation.run")
        check(bad, "no earlier result answers", seen, None)
    return bad
