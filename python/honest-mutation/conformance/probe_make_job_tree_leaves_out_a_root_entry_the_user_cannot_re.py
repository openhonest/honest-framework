# scenario: make_job_tree leaves out a root entry the user cannot read
# inherits: hd=python/honest-mutation/honest-mutation.hd::make_job_tree -> feature=specs/features/honest-mutation.feature::make_job_tree leaves out a root entry the user cannot read
"""make_job_tree leaves out a root entry the user cannot read."""

import json, os, pathlib, tempfile
import honest_mutation.run as unit
from _support import canonical

def check(bad, label, got, expect):
    if got != expect:
        bad.append(f"{label}: got {got!r}, expected {expect!r}")


def probe_make_job_tree_leaves_out_a_root_entry_the_user_cannot_re():
    bad = canonical()
    with tempfile.TemporaryDirectory() as tmp:
        root = pathlib.Path(tmp, "root").resolve()
        (root / "mod/src").mkdir(parents=True); (root / "mod/conformance").mkdir(); (root / "other").mkdir(); (root / "other/o.txt").write_text("o")
        runner = root / "mod/conformance/run_conformance.py"; runner.write_text("x = 1\n")
        target = root / "mod/src/m.py"; target.write_text("MARK = 0\n")
        locked = root / "locked.lock"; locked.write_text("secret"); locked.chmod(0)
        base = pathlib.Path(tmp, "base"); base.mkdir()
        try:
            tree = unit.make_job_tree(str(base), str(runner), {"path": str(target), "source": "MARK = 1\n"}, {"pid": 5, "start": None})
        finally:
            locked.chmod(0o644)
        check(bad, "answered a tree", tree is not None, True)
        top = pathlib.Path(tree["top"]) if tree else base
        check(bad, "readable folder copied", (top / "other/o.txt").exists(), True)
        check(bad, "source in the copy", (top / "mod/src/m.py").read_text() if tree else None, "MARK = 1\n")
        check(bad, "unreadable file absent or still unreadable", (not (top / "locked.lock").exists()) or (not os.access(top / "locked.lock", os.R_OK)), True)
        unit.remove_job_tree(str(top))
    return bad
