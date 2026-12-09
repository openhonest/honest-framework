# scenario: remove_job_tree removes the directory and not what its links point at
# inherits: hd=python/honest-mutation/honest-mutation.hd::remove_job_tree -> feature=specs/features/honest-mutation.feature::remove_job_tree removes the directory and not what its links point at
"""remove_job_tree removes the directory and not what its links point at."""

import os, pathlib, tempfile
import honest_mutation.run as unit
from _support import canonical

def check(bad, label, got, expect):
    if got != expect:
        bad.append(f"{label}: got {got!r}, expected {expect!r}")


def probe_remove_job_tree_removes_the_directory_and_not_what_its():
    bad = canonical()
    with tempfile.TemporaryDirectory() as tmp:
        outside = pathlib.Path(tmp, "outside"); outside.mkdir(); (outside / "keep.txt").write_text("k")
        top = pathlib.Path(tmp, "top"); top.mkdir(); os.symlink(outside, top / "link"); (top / "file").write_text("f")
        unit.remove_job_tree(str(top))
        check(bad, "removed", top.exists(), False)
        check(bad, "link target kept", (outside / "keep.txt").read_text(), "k")
        unit.remove_job_tree(str(top))
        check(bad, "absent is no fault", top.exists(), False)
    return bad
