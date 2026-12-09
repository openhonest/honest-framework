# scenario: run_in_workspace refuses a wrong package selection
# inherits: hd=python/honest-mutation/honest-mutation-workspace.hd::run_in_workspace -> feature=specs/features/honest-mutation-workspace.feature::run_in_workspace refuses a wrong package selection
"""run_in_workspace refuses a wrong package selection."""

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


def probe_workspace_child_refuses_a_wrong_package():
    bad = canonical()
    decoy = {"honest_mutation/__init__.py": "", "honest_mutation/run.py": "x = 1\n"}

    def refused(label, files, script, cwd=None, environment=None, before=lambda root: None):
        with tempfile.TemporaryDirectory() as tmp:
            root = case(tmp, files)
            before(root)
            seen, done = ran(root, script, cwd and f"{root}/{cwd}", environment)
            check(bad, label, [seen, str(done).startswith("refused")], [None, True])

    def alter(root):
        target = pathlib.Path(root, ".harness/src/honest_mutation/run.py")
        target.write_text(target.read_text() + "\n# altered\n")

    refused("a package in the working directory", decoy, REPORT)
    refused("a copy changed after the pin", {}, REPORT, before=alter)
    refused("a caller's PYTHONPATH", {}, REPORT, environment={"PYTHONPATH": str(SRC)})
    refused("a module of the older layout", {"mutate_report_run.py": ""}, "import mutate_report_run\n" + REPORT)
    refused("nothing imported", {}, "import json, sys\njson.dump({}, open(sys.argv[2], 'w'))")
    refused("a package from elsewhere", {"other/" + k: v for k, v in decoy.items()}, "import sys, os\nsys.path.insert(0, os.path.abspath('other'))\n" + REPORT)
    return bad
