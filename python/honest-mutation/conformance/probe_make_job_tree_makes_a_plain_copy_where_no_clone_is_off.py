# scenario: make_job_tree makes a plain copy where no clone is offered
# inherits: hd=python/honest-mutation/honest-mutation.hd::make_job_tree -> feature=specs/features/honest-mutation.feature::make_job_tree makes a plain copy where no clone is offered
"""make_job_tree makes a plain copy where no clone is offered."""

import os, pathlib, sys, tempfile
import honest_mutation.run as unit
from _support import canonical

def check(bad, label, got, expect):
    if got != expect:
        bad.append(f"{label}: got {got!r}, expected {expect!r}")


def probe_make_job_tree_makes_a_plain_copy_where_no_clone_is_off():
    bad = canonical()
    with tempfile.TemporaryDirectory() as tmp:
        root = pathlib.Path(tmp, "root").resolve()
        (root / "mod/src").mkdir(parents=True); (root / "mod/conformance").mkdir(); (root / "other").mkdir(); (root / "other/o.txt").write_text("o")
        runner = root / "mod/conformance/run_conformance.py"; runner.write_text("x = 1\n")
        target = root / "mod/src/m.py"; target.write_text("MARK = 0\n")
        base = pathlib.Path(tmp, "base"); base.mkdir()
        real = sys.platform
        sys.platform = "linux"
        try:
            tree = unit.make_job_tree(str(base), str(runner), {"path": str(target), "source": "MARK = 1\n"}, {"pid": 5, "start": None})
        finally:
            sys.platform = real
        check(bad, "answered a tree", tree is not None, True)
        top = pathlib.Path(tree["top"]) if tree else base
        check(bad, "other copied", (top / "other/o.txt").read_text() if tree else None, "o")
        a, b = os.stat(top / "other/o.txt"), os.stat(root / "other/o.txt")
        check(bad, "a different file", (a.st_ino, a.st_dev) != (b.st_ino, b.st_dev), True)
        (top / "other/o.txt").write_text("changed")
        check(bad, "a write does not reach the workspace", (root / "other/o.txt").read_text(), "o")
        check(bad, "source in the copy", (top / "mod/src/m.py").read_text() if tree else None, "MARK = 1\n")
        check(bad, "workspace file untouched", target.read_text(), "MARK = 0\n")
        unit.remove_job_tree(str(top))
    return bad
