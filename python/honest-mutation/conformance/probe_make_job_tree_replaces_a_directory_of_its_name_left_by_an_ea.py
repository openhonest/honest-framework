# scenario: make_job_tree replaces a directory of its name left by an earlier process
# inherits: hd=python/honest-mutation/honest-mutation.hd::make_job_tree -> feature=specs/features/honest-mutation.feature::make_job_tree replaces a directory of its name left by an earlier process
"""make_job_tree replaces a directory of its name left by an earlier process."""

import json, os, pathlib, signal, subprocess, sys, tempfile
import honest_mutation.run as unit
from _support import canonical

def check(bad, label, got, expect):
    if got != expect:
        bad.append(f"{label}: got {got!r}, expected {expect!r}")

def ended():
    child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
    start = unit.process_start(child.pid)
    child.kill(); child.wait()
    return child.pid, start


def probe_make_job_tree_replaces_a_directory_of_its_name_left_by_an_ea():
    bad = canonical()
    with tempfile.TemporaryDirectory() as tmp:
        root = pathlib.Path(tmp, "root").resolve()
        (root / "mod/src").mkdir(parents=True); (root / "mod/conformance").mkdir()
        runner = root / "mod/conformance/run_conformance.py"; runner.write_text("x = 1\n")
        target = root / "mod/src/m.py"; target.write_text("MARK = 0\n")
        base = pathlib.Path(tmp, "base"); base.mkdir()
        stale = base / f"honest-mutation-job-{os.getpid()}"; stale.mkdir(); (stale / "old.txt").write_text("old")
        tree = unit.make_job_tree(str(base), str(runner), {"path": str(target), "source": "MARK = 1\n"}, {"pid": 5, "start": None})
        check(bad, "answered a tree", tree is not None, True)
        top = pathlib.Path(tree["top"]) if tree else stale
        check(bad, "old file gone", (top / "old.txt").exists(), False)
        check(bad, "source in the copy", (top / "mod/src/m.py").read_text() if tree else None, "MARK = 1\n")
        unit.remove_job_tree(str(top))
    return bad
