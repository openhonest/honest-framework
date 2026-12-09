# scenario: run_report keeps the documented commands and exit statuses
# inherits: hd=python/honest-mutation/honest-mutation.hd::run_report -> feature=specs/features/honest-mutation.feature::run_report keeps the documented commands and exit statuses -> test=python/honest-mutation/conformance/probe_mutate_launcher_keeps_the_documented_statuses.py::probe_mutate_launcher_keeps_the_documented_statuses
"""run_report keeps the documented commands and exit statuses."""

import os
import pathlib
import tempfile

from _launcher import LAUNCHER, host, module, workspace
from _support import check


def probe_mutate_launcher_keeps_the_documented_statuses():
    if not LAUNCHER.is_file():
        return ["python/mutate.py is absent"]
    bad = []
    cases = [("no selector", {}, [], 0), ("all caught", module("fx", "caught"), ["fx"], 0), ("a survivor", module("fx", "survivor"), ["fx"], 1),
             ("narrowed", module("fx", "caught"), ["fx:__init__"], 0), ("report written", module("fx", "caught"), ["--evidence-report={root}/out.json", "fx"], 0),
             ("invalid request", module("fx", "caught"), ["--evidence-report", "fx"], 3), ("report cannot be written", module("fx", "caught"), ["--evidence-report={root}/honest-fx", "fx"], 3)]
    for label, files, arguments, status in cases:
        with tempfile.TemporaryDirectory() as tmp:
            root = os.path.realpath(tmp)
            workspace(root, files)
            done = host([f"{root}/mutate.py", *[a.format(root=root) for a in arguments]], root)
            check(bad, f"{label} status", done.returncode, status)
            check(bad, f"{label} ran a suite", pathlib.Path(root, "runs.log").exists(), label not in ("no selector", "invalid request"))
            if label == "report written":
                check(bad, "the report exists", pathlib.Path(root, "out.json").is_file(), True)
    return bad
