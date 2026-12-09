# scenario: make_job_tree removes its directory and answers NOTHING when the copy fails
# inherits: hd=python/honest-mutation/honest-mutation.hd::make_job_tree -> feature=specs/features/honest-mutation.feature::make_job_tree removes its directory and answers NOTHING when the copy fails
"""make_job_tree removes its directory and answers NOTHING when the copy fails."""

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


def probe_make_job_tree_removes_its_directory_and_answers_nothing_w():
    bad = canonical()
    with tempfile.TemporaryDirectory() as tmp:
        root = pathlib.Path(tmp, "root").resolve()
        (root / "mod/conformance").mkdir(parents=True)
        runner = root / "mod/conformance/run_conformance.py"; runner.write_text("x = 1\n")
        base = pathlib.Path(tmp, "base"); base.mkdir()
        answer = unit.make_job_tree(str(base), str(runner), {"path": str(pathlib.Path(tmp, "elsewhere.py")), "source": "x\n"}, {"pid": 5, "start": None})
        check(bad, "answer", answer, None)
        check(bad, "no directory left", sorted(p.name for p in base.glob("honest-mutation-job-*")), [])
    return bad
