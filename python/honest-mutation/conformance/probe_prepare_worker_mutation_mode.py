# scenario: prepare_worker sets mutation mode before any suite code
# inherits: hd=python/honest-mutation/honest-mutation.hd::prepare_worker -> feature=specs/features/honest-mutation.feature::prepare_worker sets mutation mode before any suite code
"""prepare_worker sets mutation mode before any suite code."""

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
suite = unit.prepare_worker(root, "fx", payload["fixture_dir"], {})
out["at_compile"] = seen
out["first_path"] = sys.path[0]
out["argv"] = sys.argv
out["finder_installed"] = any(f is suite["finder"] for f in sys.meta_path)
out["keys"] = sorted(suite)
out["runner_path"] = str(suite["runner_path"])
out["package"] = suite["package"]
out["code_file"] = suite["runner_code"].co_filename
out["postgres_root"] = os.environ.get("HONEST_MUTATION_POSTGRES_ROOT")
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


def probe_prepare_worker_mutation_mode():
    bad = []
    for before in (None, "0"):
        with tempfile.TemporaryDirectory() as tmp:
            root = os.path.realpath(tmp)
            build_tree(root, FILES)
            seen, done = child(root, CHILD, {"root": root, "fixture_dir": None}, root, {"HONEST_MUTATION": before}, 60)
            if seen is None:
                bad.append(f"parent {before}: {done}")
                continue
            check(bad, f"parent {before} at compile", seen["at_compile"], ["1"])
            log = pathlib.Path(root, "honest-fx/conformance/mode.log")
            check(bad, f"parent {before} while running", log.read_text() if log.exists() else None, "1")
    return bad
