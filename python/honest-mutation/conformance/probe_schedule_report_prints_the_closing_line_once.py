# scenario: schedule_report prints the closing line once after the module and before the session ends
# inherits: hd=python/honest-mutation/honest-mutation.hd::schedule_report -> feature=specs/features/honest-mutation.feature::schedule_report prints the closing line once after the module and before the session ends -> test=python/honest-mutation/conformance/probe_schedule_report_prints_the_closing_line_once.py::probe_schedule_report_prints_the_closing_line_once
"""schedule_report prints the closing line once after the module and before the session ends."""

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


def probe_schedule_report_prints_the_closing_line_once():
    bad = canonical()
    for label, plan, status in (("all caught", ALL_CAUGHT, 0), ("a survivor", SURVIVOR, 1)):
        run = run_in_tree(REPORT, plan)
        order = names(run)
        check(bad, f"{label}: no failure", run["raised"], None)
        check(bad, f"{label}: print_closing once, with the gate status", [entry[1] for entry in calls(run, "print_closing")], [(status,)])
        check(bad, f"{label}: after print_module and before end_session", order.index("print_module") < order.index("print_closing") < order.index("end_session"), True)
        check(bad, f"{label}: print_module and end_session once each", (order.count("print_module"), order.count("end_session")), (1, 1))
        check(bad, f"{label}: the returned status", run["status"], status)
    return bad
