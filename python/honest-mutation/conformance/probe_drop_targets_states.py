# scenario: drop_targets answers whether cleanup succeeded and keeps no error text
# inherits: hd=python/honest-mutation/honest-mutation.hd::drop_targets -> feature=specs/features/honest-mutation.feature::drop_targets answers whether cleanup succeeded and keeps no error text
"""drop_targets answers whether cleanup succeeded and keeps no error text."""

from _workspace import build_tree as copy_source_tree, child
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


CHILD = r"""
import json, os, sys
payload, result_path = json.loads(sys.argv[1]), sys.argv[2]
root = payload["root"]
import honest_mutation.run as unit
out = {}
import types
out["absent"] = unit.drop_targets()
calls = []
module = types.ModuleType("postgres_fixture")
module._drop_targets = lambda: calls.append(1)
sys.modules["postgres_fixture"] = module
out["succeeds"] = unit.drop_targets()
out["calls"] = len(calls)
def fail():
    raise RuntimeError("boom")
module._drop_targets = fail
try:
    out["raises"] = unit.drop_targets()
except BaseException as error:
    out["raises"] = "raised " + type(error).__name__
def observe(label):
    try:
        out[label] = unit.drop_targets()
    except BaseException as error:
        out[label] = "raised " + type(error).__name__
def leave():
    raise SystemExit("exit boom")
module._drop_targets = leave
observe("base")
def lookup(name):
    raise RuntimeError("lookup boom")
del module._drop_targets
module.__getattr__ = lookup
observe("lookup")
del module.__getattr__
asked = []
class Mute(Exception):
    def __str__(self):
        asked.append(1)
        return "5e" * 16
    __repr__ = __str__
def mute():
    raise Mute()
module._drop_targets = mute
observe("mute")
out["asked"] = len(asked)
with open(result_path, "w") as handle:
    json.dump(out, handle, default=repr)
"""

from honest_mutation.run import drop_targets  # noqa: E402,F401 - the real function, run in the child


def probe_drop_targets_states():
    bad = []
    with tempfile.TemporaryDirectory() as tmp:
        root = os.path.realpath(tmp)
        build_tree(root, {})
        seen, done = child(root, CHILD, {"root": root}, root, {}, 30)
        if seen is None:
            return [f"child: {done}"]
        check(bad, "answers", seen, {"absent": True, "succeeds": True, "calls": 1, "raises": False, "base": False, "lookup": False, "mute": False, "asked": 0})
    return bad
