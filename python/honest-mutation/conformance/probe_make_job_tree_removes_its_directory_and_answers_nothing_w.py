# scenario: make_job_tree removes its directory and answers NOTHING when the copy fails
# inherits: hd=python/honest-mutation/honest-mutation.hd::make_job_tree -> feature=specs/features/honest-mutation.feature::make_job_tree removes its directory and answers NOTHING when the copy fails
"""make_job_tree removes its directory and answers NOTHING when the copy fails."""

import errno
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
        for number in (errno.ENOSPC, errno.EDQUOT):
            previous = sys.getprofile()

            def refuse_owner_write(frame, event, result):
                caller = frame.f_back
                if (event == "call" and frame.f_code.co_name == "write_text"
                        and caller is not None and caller.f_code is unit.make_job_tree.__code__
                        and frame.f_locals["self"].name == "owner.json"):
                    raise OSError(number, "inert setup storage fault")

            sys.setprofile(refuse_owner_write)
            try:
                storage = unit.make_job_tree(str(base), str(runner), {"path": str(runner), "source": "x\n"}, {"pid": 5, "start": None})
            finally:
                sys.setprofile(previous)
            check(bad, "storage error number", storage, {"storage_errno": number})
            check(bad, "no partial tree left after exhausted storage", sorted(base.glob("honest-mutation-job-*")), [])
    return bad
