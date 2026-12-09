# scenario: schedule_report reports a cleanup fault on a judged change as that change and not as a stopped run
# inherits: hd=python/honest-mutation/honest-mutation.hd::schedule_report -> feature=specs/features/honest-mutation.feature::schedule_report reports a cleanup fault on a judged change as that change and not as a stopped run -> test=python/honest-mutation/conformance/probe_schedule_report_reports_a_cleanup_fault_as_that_change.py::probe_schedule_report_reports_a_cleanup_fault_as_that_change
"""schedule_report reports a cleanup fault on a judged change as that change and not as a stopped run."""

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


def carried_position_zero(handle):
    return handle["carried"] is not None and handle["carried"]["position"] == 0


def probe_schedule_report_reports_a_cleanup_fault_as_that_change():
    bad = canonical()
    run = run_in_tree(REPORT, ALL_CAUGHT, reap_fails=carried_position_zero)
    check(bad, "no failure", run["raised"], None)
    gate = calls(run, "tally_gate")[0][1]
    check(bad, "the change whose worker could not be reaped is undecided with harness_fault", (gate[1][0]["observation"], gate[1][0]["cause"]), ("undecided", "harness_fault"))
    check(bad, "the other change is caught", gate[1][1]["observation"], "caught")
    check(bad, "the module's stopped is NOTHING", gate[4], None)
    check(bad, "the report is complete and the gate verdict failed", ((run["document"] or {}).get("complete"), (run["document"] or {}).get("gate_verdict")), (True, "failed"))
    check(bad, "the status is 1", run["status"], 1)
    clean = run_in_tree(REPORT, ALL_CAUGHT)
    check(bad, "without the fault the verdict is passed and the status 0", ((clean["document"] or {}).get("gate_verdict"), clean["status"]), ("passed", 0))
    return bad
