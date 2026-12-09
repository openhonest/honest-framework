"""A synthetic workspace around the launcher under test: a copy of python/mutate.py beside a copy of the package."""

import os
import pathlib
import shutil
import subprocess
import sys

from _support import SRC

HERE = pathlib.Path(__file__).resolve().parent
LAUNCHER = HERE.parents[1] / "mutate.py"
SUITE = """import pathlib, sys
root = pathlib.Path((pathlib.Path(__file__).resolve().parents[2] / "runs_root.txt").read_text())
with open(root / "runs.log", "a") as log:
    log.write("run\\n")
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "src"))
from honest_@M@ import f
sys.exit(0 if @HOLDS@ else 1)
"""
HOLDS = {"caught": "f() == 1", "survivor": "[f()]"}


def module(name, holds):
    return {f"honest-{name}/src/honest_{name}/__init__.py": "def f():\n    return 1\n",
            f"honest-{name}/conformance/run_conformance.py": SUITE.replace("@M@", name).replace("@HOLDS@", HOLDS[holds]),
            f"honest-{name}/pyproject.toml": f"[project]\nname = 'honest-{name}'\n"}


def workspace(root, files):
    shutil.copy(LAUNCHER, pathlib.Path(root, "mutate.py"))
    shutil.copytree(SRC / "honest_mutation", pathlib.Path(root, "honest-mutation/src/honest_mutation"), ignore=shutil.ignore_patterns("__pycache__"))
    for path, text in {"pyproject.toml": "[tool.uv.workspace]\n", "uv.lock": "version = 1\n", "runs_root.txt": str(root), **files}.items():
        target = pathlib.Path(root, path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")


def search_path(first):
    # No entry that already offers honest_mutation, so only the launcher can choose it.
    offers = lambda entry: pathlib.Path(entry).resolve() == HERE or os.path.isdir(os.path.join(entry, "honest_mutation"))
    return os.pathsep.join([*first, *filter(lambda entry: entry and not offers(entry), sys.path)])


def host(arguments, cwd, first=(), environment=()):
    env = {**os.environ, "PYTHONPATH": search_path(first), "PYTHONDONTWRITEBYTECODE": "1", **dict(environment)}
    return subprocess.run([sys.executable, *arguments], cwd=cwd, env=env, capture_output=True, text=True, timeout=150)
