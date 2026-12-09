# scenario: run_report is entered for every invocation of the host
# inherits: hd=python/honest-mutation/honest-mutation.hd::run_report -> feature=specs/features/honest-mutation.feature::run_report is entered for every invocation of the host
"""run_report is entered for every invocation of the host."""

import json
import os
import pathlib
import tempfile

from _launcher import LAUNCHER, host, workspace
from _support import check

BOUNDS = {"timeout_seconds": 30, "deadline_seconds": 45, "memory_bytes": 536870912}
HOST = r"""
import json, os, runpy, sys
root, argv, result = sys.argv[1], json.loads(sys.argv[2]), sys.argv[3]
entered = []

def profile(frame, event, arg):
    code = frame.f_code
    if event == "call" and code.co_name == "run_report" and code.co_filename.endswith(os.path.join("honest_mutation", "run.py")):
        local = frame.f_locals
        entered.append({"argv": list(local["argv"]), "root": str(local["root"]), "bounds": local["bounds"],
                        "workers": local["workers"], "host_workers": frame.f_back.f_back.f_globals.get("_WORKERS")})

sys.argv = [os.path.join(root, "mutate.py"), *argv]
sys.setprofile(profile)
try:
    runpy.run_path(sys.argv[0], run_name="__main__")
    code = 0
except SystemExit as stop:
    code = stop.code
sys.setprofile(None)
with open(result, "w") as handle:
    json.dump({"entered": entered, "code": code}, handle)
"""


def probe_run_report_every_invocation():
    if not LAUNCHER.is_file():
        return ["python/mutate.py is absent"]
    bad = []
    with tempfile.TemporaryDirectory() as tmp, tempfile.TemporaryDirectory() as elsewhere:
        root, other = os.path.realpath(tmp), os.path.realpath(elsewhere)
        workspace(root, {})
        for argv, status in ((["--evidence-report", "fx"], 3), ([], 0)):
            for cwd in (root, other):
                result = pathlib.Path(other, "result.json")
                result.unlink(missing_ok=True)
                done = host(["-c", HOST, root, json.dumps(argv), str(result)], cwd)
                if not result.exists():
                    bad.append(f"{argv}: exit {done.returncode}: {done.stderr[-300:]}")
                    continue
                seen = json.loads(result.read_text())
                label = f"{argv} from {'the root' if cwd == root else 'elsewhere'}"
                check(bad, f"{label} entries", len(seen["entered"]), 1)
                check(bad, f"{label} exit", seen["code"], status)
                for one in seen["entered"]:
                    check(bad, f"{label} argv", one["argv"], argv)
                    check(bad, f"{label} root", os.path.realpath(one["root"]), root)
                    check(bad, f"{label} bounds", one["bounds"], BOUNDS)
                    check(bad, f"{label} workers", one["workers"], one["host_workers"])
                    check(bad, f"{label} at least one worker", one["workers"] >= 1, True)
    return bad
