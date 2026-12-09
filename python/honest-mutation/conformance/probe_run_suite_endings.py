# scenario: run_suite names how the suite ended
# inherits: hd=python/honest-mutation/honest-mutation.hd::run_suite -> feature=specs/features/honest-mutation.feature::run_suite names how the suite ended
"""run_suite names how the suite ended."""

from _workspace import build_tree as copy_source_tree, child
from honest_mutation.run import read_replication_laws
import errno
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
import signal
for number in (signal.SIGINT, signal.SIGTERM):
    signal.signal(number, signal.SIG_DFL)
suite = unit.prepare_worker(root, "fx", None, {})
out["runs"] = []
for task in payload["tasks"]:
    try:
        out["runs"].append(unit.run_suite(suite, task, payload["timeout"], False))
    except BaseException as error:
        out["runs"].append({"raised": type(error).__name__})
out["handlers_restored"] = all(signal.getsignal(n) == signal.SIG_DFL for n in (signal.SIGINT, signal.SIGTERM))
sys.modules.pop("honest_fx", None)
sys.path.insert(0, os.path.join(root, "honest-fx", "src"))
import honest_fx
out["after"] = getattr(honest_fx, "ON_DISK", False)
with open(result_path, "w") as handle:
    json.dump(out, handle, default=repr)
"""

RUNNER = """import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "src"))
import honest_fx
honest_fx.behave()
"""
FILES = {"honest-fx/src/honest_fx/__init__.py": "def behave():\n    raise ValueError('disk source')\n",
         "honest-fx/conformance/run_conformance.py": RUNNER}


def job(root, position, body):
    return {"position": position, "fqmn": "honest_fx", "path": f"{root}/honest-fx/src/honest_fx/__init__.py",
            "source": "def behave():\n" + "".join(f"    {line}\n" for line in body.split("; "))}


def run_child(bad, files, payload_of, environment):
    with tempfile.TemporaryDirectory() as tmp:
        root = os.path.realpath(tmp)
        build_tree(root, files)
        seen, done = child(root, CHILD, {"root": root, **payload_of(root)}, root, environment, 60)
        if seen is None:
            bad.append(f"child: {done}")
        return seen

from honest_mutation.run import run_suite  # noqa: E402,F401 - the real function, run in the child

_CASES = [
    ("return None", "returned", None),
    ("import sys; sys.exit()", "exit_zero", None),
    ("raise SystemExit(0)", "exit_zero", None),
    ("raise SystemExit(2)", "exit_nonzero", None),
    ("raise MemoryError", "memory_error", None),
    ("import errno; raise OSError(errno.ENOSPC, 'full')", "os_error", errno.ENOSPC),
    ("raise TimeoutError", "suite_exception", None),
    ("raise ValueError", "suite_exception", None),
]


def probe_run_suite_endings():
    bad = []

    def payload(root):
        tasks = [job(root, i, body) for i, (body, _, _) in enumerate(_CASES)]
        loading = {**job(root, 99, "return None"), "source": "raise RuntimeError('load')\n"}
        return {"tasks": [*tasks, loading], "timeout": 30}

    seen = run_child(bad, FILES, payload, {})
    if seen:
        # TimeoutError is an OSError subclass; the declaration still names it suite_exception.
        expect = [{"ending": ending, "errno": number} for _, ending, number in _CASES]
        expect.append({"ending": "suite_exception", "errno": None})
        names = [body for body, _, _ in _CASES] + ["source raises while loading"]
        for name, got, want in zip(names, seen["runs"], expect):
            check(bad, name, got, want)
        check(bad, "runs answered", len(seen["runs"]), len(expect))
    return bad
