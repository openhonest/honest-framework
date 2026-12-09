# scenario: prepare_worker loads the suite from under the given root
# inherits: hd=python/honest-mutation/honest-mutation.hd::prepare_worker -> feature=specs/features/honest-mutation.feature::prepare_worker loads the suite from under the given root
"""prepare_worker loads the suite from under the given root."""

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
import honest_mutation.run as unit
out = {}
seen = []
runner = os.path.join(root, "honest-fx", "conformance", "run_conformance.py")
def hook(event, args):
    if event == "compile" and str(args[1]) == runner:
        seen.append(os.environ.get("HONEST_MUTATION"))
sys.addaudithook(hook)
import tempfile
suite = unit.prepare_worker(root, "fx", payload["fixture"], {})
out["temporary"] = [os.environ.get("HONEST_MUTATION_POSTGRES_TARGET"), os.environ.get("TMPDIR"), tempfile.tempdir]
out["at_compile"] = seen
out["bytecode"] = [sys.dont_write_bytecode, os.environ.get("PYTHONDONTWRITEBYTECODE")]
out["tree_base"] = suite["tree_base"]
out["first_path"] = sys.path[0]
out["argv"] = sys.argv
out["finder_installed"] = any(f is suite["finder"] for f in sys.meta_path)
out["keys"] = sorted(suite)
out["runner_path"] = str(suite["runner_path"])
out["package"] = suite["package"]
out["code_file"] = suite["runner_code"].co_filename
run = unit.run_suite(suite, {"position": -1, "fqmn": "honest_fx", "path": os.path.join(root, "x.py"), "source": ""}, 30, False)
out["ending"] = run["ending"]
with open(result_path, "w") as handle:
    json.dump(out, handle, default=repr)
"""

_RUNNER = """import os, pathlib
pathlib.Path(__file__).with_name("mode.log").write_text(str(os.environ.get("HONEST_MUTATION")))
"""
FILES = {"honest-fx/conformance/run_conformance.py": _RUNNER}

from honest_mutation.run import prepare_worker  # noqa: E402,F401 - the real function, run in the child


def probe_prepare_worker_given_root():
    bad = []
    for present in (True, False):
        with tempfile.TemporaryDirectory() as tmp, tempfile.TemporaryDirectory() as other:
            root = os.path.realpath(tmp)
            build_tree(root, FILES)
            directory = os.path.join(root, "job")
            os.mkdir(directory)
            fixture = {"database": "d", "role": "r", "directory": directory, "target": "postgresql://unused"} if present else None
            decoy = pathlib.Path(other, "honest-fx/conformance/run_conformance.py")
            decoy.parent.mkdir(parents=True)
            decoy.write_text("")
            seen, done = child(root, CHILD, {"root": root, "fixture": fixture}, os.path.realpath(other),
                               {"HONEST_MUTATION_POSTGRES_TARGET": None, "TMPDIR": None}, 60)
            if seen is None:
                bad.append(f"fixture {present}: {done}")
                continue
            conformance = os.path.join(root, "honest-fx", "conformance")
            runner = os.path.join(conformance, "run_conformance.py")
            check(bad, "first import path", seen["first_path"], conformance)
            check(bad, "argv", seen["argv"], [runner])
            check(bad, "finder installed", seen["finder_installed"], True)
            check(bad, "suite fields", seen["keys"], ["finder", "package", "runner_code", "runner_path", "tree_base"])
            check(bad, "runner path", seen["runner_path"], runner)
            check(bad, "no bytecode written", seen["bytecode"], [True, "1"])
            check(bad, "tree base is the temporary directory named before preparing", seen["tree_base"], None)
            check(bad, "compiled from", seen["code_file"], runner)
            check(bad, "package", seen["package"], "honest_fx")
            check(bad, f"fixture {present} target, TMPDIR, tempdir", seen["temporary"], ["postgresql://unused", directory, directory] if present else [None, None, None])
    return bad
