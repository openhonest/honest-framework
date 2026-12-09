# scenario: run_suite locates a loaded module without a __file__ by its __path__
# inherits: hd=python/honest-mutation/honest-mutation.hd::run_suite -> feature=specs/features/honest-mutation.feature::run_suite locates a loaded module without a __file__ by its __path__
"""run_suite locates a loaded module without a __file__ by its __path__."""

from _workspace import build_tree as copy_source_tree, child
from honest_mutation.run import read_replication_laws
import importlib.util
import json
import os
import pathlib
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent.parent
BOUNDS = {"timeout_seconds": 30, "deadline_seconds": 45, "memory_bytes": 536870912}


def check(bad, label, got, expect):
    if got != expect:
        bad.append(f"{label}: got {got!r}, expected {expect!r}")


def build_tree(root, files):
    copy_source_tree(root, {"pyproject.toml": "[tool.uv.workspace]\n", "uv.lock": "version = 1\n", **files})

    # Empty addresses are right only for a module that lists no replication law.
    for module in {path.split("/")[0].removeprefix("honest-") for path in files if path.startswith("honest-")}:
        assert read_replication_laws(root, module) == [], f"{module} is on the replication path"


CHILD = r"""
import json, os, sys
payload, result_path = json.loads(sys.argv[1]), sys.argv[2]
root = payload["root"]
import types
import honest_mutation.run as unit
suite = unit.prepare_worker(root, "fx", None, {})
import space
if payload["filename"] == "absent":
    space.__dict__.pop("__file__", None)
else:
    space.__file__ = ""
outsider = types.ModuleType("outsider")
sys.modules["outsider"] = outsider
job = {"position": 0, "fqmn": "honest_fx", "path": root + "/honest_fx.py", "source": ""}
out = {"file": space.__dict__.get("__file__", "absent"), "run": unit.run_suite(suite, job, 30, False)}
out["outsider kept"] = sys.modules.get("outsider") is outsider
with open(root + "/seen") as handle:
    out["loaded at runner"] = handle.read()
with open(result_path, "w") as handle:
    json.dump(out, handle, default=repr)
"""

from honest_mutation.run import run_suite  # noqa: E402,F401 - the real function, run in the child


def observe(bad, files, payload):
    with tempfile.TemporaryDirectory() as tmp:
        root = os.path.realpath(tmp)
        build_tree(root, {path: text.replace('@ROOT@', root) for path, text in files.items()})
        seen, done = child(root, CHILD, {'root': root, **payload}, root, {}, 60)
    if seen is None:
        bad.append(f'child: {done}')
    return seen


FILES = {'honest-fx/conformance/run_conformance.py': 'import pathlib, sys\npathlib.Path("@ROOT@/seen").write_text(str("space" in sys.modules))\n', "honest-fx/conformance/space/member.py": ""}


def probe_run_suite_namespace_package():
    bad = []
    for filename, left in (("absent", "absent"), ("empty", "")):
        seen = observe(bad, FILES, {"filename": filename})
        if seen:
            check(bad, filename, seen, {"file": left, "run": {"ending": "returned", "errno": None}, "outsider kept": True, "loaded at runner": "False"})
    return bad
