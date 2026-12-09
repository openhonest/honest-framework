# scenario: schedule_report prints no repeat diagnostic for a module without a repeated identity
# inherits: hd=python/honest-mutation/honest-mutation.hd::schedule_report -> feature=specs/features/honest-mutation.feature::schedule_report prints no repeat diagnostic for a module without a repeated identity -> test=python/honest-mutation/conformance/probe_schedule_report_prints_no_repeat_diagnostic_without_a_repeated_identity.py::probe_schedule_report_prints_no_repeat_diagnostic_without_a_repeated_identity
"""schedule_report prints no repeat diagnostic for a module without a repeated identity."""

import contextlib
import json
import pathlib
import tempfile

from _support import canonical, check, drive_report, report_tree

REPORT = ["--evidence-report=out.json", "x"]
PLAIN = ["x"]


def ALL_CAUGHT(job):
    return "returned" if job["position"] == -1 else "exit_nonzero"


def SURVIVOR(job):
    return "returned" if job["position"] in (-1, 0) else "exit_nonzero"


def names(run):
    return [entry[0] for entry in run["log"]]


def calls(run, name):
    return [entry for entry in run["log"] if entry[0] == name]


def run_in_tree(argv, plan, workers=2, **more):
    with tempfile.TemporaryDirectory() as tmp, contextlib.chdir(tmp):
        root = report_tree(tmp)
        run = drive_report(argv, root, workers, plan, **more)
        out = pathlib.Path("out.json")
        run["root"], run["document"] = root, (json.loads(out.read_bytes()) if out.exists() else None)
    return run


def probe_schedule_report_prints_no_repeat_diagnostic_without_a_repeated_identity():
    bad = canonical()
    for label, plan in (("every change caught", ALL_CAUGHT), ("one change survives", SURVIVOR), ("the unchanged source caught", lambda job: "exit_nonzero")):
        run = run_in_tree(PLAIN, plan)
        check(bad, f"{label}: no failure", run["raised"], None)
        check(bad, f"{label}: the module has no repeated located identity", len({(c["unit"], c["location"], c["change_kind"], c["original"], c["replacement"]) for c in calls(run, "build_inventory")[0][2]["candidates"]}), len(calls(run, "build_inventory")[0][2]["candidates"]))
        check(bad, f"{label}: print_repeat is not called", calls(run, "print_repeat"), [])
        check(bad, f"{label}: no repeat text", "repeat" in (run["stdout"] + run["stderr"]).lower(), False)
    return bad
