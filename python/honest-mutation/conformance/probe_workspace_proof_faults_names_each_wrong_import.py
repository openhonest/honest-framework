# scenario: proof_faults names every way an import can be wrong
# inherits: hd=python/honest-mutation/honest-mutation-workspace.hd::proof_faults -> feature=specs/features/honest-mutation-workspace.feature::proof_faults names every way an import can be wrong
"""proof_faults names every way an import can be wrong."""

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


def probe_workspace_proof_faults_names_each_wrong_import():
    bad = canonical()
    faults = getattr(workspace, "proof_faults", None)
    if faults is None:
        return bad + ["proof_faults is absent"]
    copy, pin = "/w/.harness/src/honest_mutation", {"run.py": "aa", "__init__.py": "bb"}
    good = {"honest_mutation": [copy + "/__init__.py", "bb"], "honest_mutation.run": [copy + "/run.py", "aa"]}
    check(bad, "the copy", faults(good, copy, pin), [])
    for label, loaded in [("nothing", {}), ("older layout", {**good, "mutate_report_run": ["/w/mutate_report_run.py", "cc"]}),
                          ("outside", {**good, "honest_mutation.run": ["/w/honest_mutation/run.py", "aa"]}),
                          ("deeper", {**good, "honest_mutation.run": [copy + "/x/run.py", "aa"]}),
                          ("digest", {**good, "honest_mutation.run": [copy + "/run.py", "ab"]}),
                          ("unpinned", {**good, "honest_mutation.extra": [copy + "/extra.py", "aa"]})]:
        check(bad, label, len(faults(loaded, copy, pin)) > 0, True)
    return bad
