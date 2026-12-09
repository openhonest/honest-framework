# scenario: schedule_report prints the closing advice once for a run with a survivor
# inherits: hd=python/honest-mutation/honest-mutation.hd::schedule_report -> feature=specs/features/honest-mutation.feature::schedule_report prints the closing advice once for a run with a survivor -> test=python/honest-mutation/conformance/probe_schedule_report_prints_the_closing_advice_once_for_a_survivor.py::probe_schedule_report_prints_the_closing_advice_once_for_a_survivor
"""schedule_report prints the closing advice once for a run with a survivor."""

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


def probe_schedule_report_prints_the_closing_advice_once_for_a_survivor():
    bad = canonical()
    run = run_in_tree(PLAIN, SURVIVOR)
    check(bad, "no failure", run["raised"], None)
    check(bad, "print_closing once with status 1", [entry[1] for entry in calls(run, "print_closing")], [(1,)])
    check(bad, "the status is 1", run["status"], 1)
    check(bad, "the survivor is named", "SURVIVED" in run["stdout"], True)
    check(bad, "the advice is on stderr once", run["stderr"].count("add a conformance case that catches each survivor above"), 1)
    check(bad, "no report was requested, so none was written", run["document"], None)
    check(bad, "no session ended", calls(run, "end_session"), [])
    return bad
