# scenario: run_report runs the honest_mutation beside mutate.py
# inherits: hd=python/honest-mutation/honest-mutation.hd::run_report -> feature=specs/features/honest-mutation.feature::run_report runs the honest_mutation beside mutate.py -> test=python/honest-mutation/conformance/probe_mutate_launcher_runs_the_package_beside_it.py::probe_mutate_launcher_runs_the_package_beside_it
"""run_report runs the honest_mutation beside mutate.py."""

import os
import pathlib
import tempfile

from _launcher import LAUNCHER, host, module, workspace
from _support import check


def probe_mutate_launcher_runs_the_package_beside_it():
    if not LAUNCHER.is_file():
        return ["python/mutate.py is absent"]
    bad = []
    decoy = "import pathlib, sys\npathlib.Path(__file__).with_name('imported').touch()\nsys.exit(7)\n"
    with tempfile.TemporaryDirectory() as tmp, tempfile.TemporaryDirectory() as elsewhere:
        root, other = os.path.realpath(tmp), os.path.realpath(elsewhere)
        workspace(root, module("fx", "caught"))
        for folder in ("on_path", "."):
            pathlib.Path(other, folder, "honest_mutation").mkdir(parents=True)
            pathlib.Path(other, folder, "honest_mutation", "__init__.py").write_text(decoy)
        done = host([f"{root}/mutate.py", "fx"], other, first=[f"{other}/on_path"])
        check(bad, "status", done.returncode, 0)
        check(bad, "no other package was imported", [str(p) for p in pathlib.Path(other).rglob("imported")], [])
        check(bad, "the suite of the host's folder ran", pathlib.Path(root, "runs.log").exists(), True)
    return bad
