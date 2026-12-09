# scenario: make_job_tree mirrors the workspace and writes the job source only inside the copy
# inherits: hd=python/honest-mutation/honest-mutation.hd::make_job_tree -> feature=specs/features/honest-mutation.feature::make_job_tree mirrors the workspace and writes the job source only inside the copy
"""make_job_tree mirrors the workspace and writes the job source only inside the copy."""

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


def probe_make_job_tree_mirrors_the_workspace_and_writes_the_job():
    bad = canonical()
    with tempfile.TemporaryDirectory() as tmp:
        root = pathlib.Path(tmp, "root").resolve()
        (root / "mod/src").mkdir(parents=True); (root / "mod/conformance").mkdir(); (root / "other/src").mkdir(parents=True); (root / ".hidden").mkdir()
        (root / "other/src/o.py").write_text("O = 1\n"); (root / "top.txt").write_text("t")
        runner = root / "mod/conformance/run_conformance.py"; runner.write_text("x = 1\n")
        target = root / "mod/src/m.py"; target.write_text("MARK = 0\n")
        base = pathlib.Path(tmp, "base"); base.mkdir()
        tree = unit.make_job_tree(str(base), str(runner), {"path": str(target), "source": "MARK = 1\n"}, {"pid": 5, "start": "s"})
        top = pathlib.Path(tree["top"])
        check(bad, "named for the process", top.name, f"honest-mutation-job-{os.getpid()}")
        links = [str(p) for p in top.rglob("*") if p.is_symlink()]
        check(bad, "no link in the tree", links, [])
        check(bad, "other folder copied", (top / "other/src/o.py").read_text(), "O = 1\n")
        check(bad, "top file copied", (top / "top.txt").read_text(), "t")
        check(bad, "no dotted entry", (top / ".hidden").exists(), False)
        check(bad, "source in the copy", (top / "mod/src/m.py").read_text(), "MARK = 1\n")
        check(bad, "owner record", json.loads((top / "owner.json").read_text()), {"pid": 5, "start": "s"})
        check(bad, "runner in the copy", tree["runner_path"], str(top / "mod/conformance/run_conformance.py"))
        check(bad, "workspace file untouched", target.read_text(), "MARK = 0\n")
        (top / "other/src/o.py").write_text("changed")
        check(bad, "a write in the copy stays there", (root / "other/src/o.py").read_text(), "O = 1\n")
        unit.remove_job_tree(str(top))
    return bad
