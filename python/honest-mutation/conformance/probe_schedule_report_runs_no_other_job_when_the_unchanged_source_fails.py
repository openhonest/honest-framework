# scenario: schedule_report runs no other job when the unchanged source does not survive
# inherits: hd=python/honest-mutation/honest-mutation.hd::schedule_report -> feature=specs/features/honest-mutation.feature::schedule_report runs no other job when the unchanged source does not survive -> test=python/honest-mutation/conformance/probe_schedule_report_runs_no_other_job_when_the_unchanged_source_fails.py::probe_schedule_report_runs_no_other_job_when_the_unchanged_source_fails
"""schedule_report runs no other job when the unchanged source does not survive."""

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


def probe_schedule_report_runs_no_other_job_when_the_unchanged_source_fails():
    bad = canonical()
    for label, ending, observation, report in (("caught", "exit_nonzero", "caught", ("failed", "baseline_failed")), ("undecided", "alarm", "undecided", ("undecided", "baseline_undecided"))):
        run = run_in_tree(REPORT, lambda job, ending=ending: ending)
        check(bad, f"{label}: no failure", run["raised"], None)
        check(bad, f"{label}: no job but the unchanged source is sent", [entry[1][1] for entry in calls(run, "send")], [-1])
        check(bad, f"{label}: one schedule only", len(calls(run, "start_schedule")), 1)
        gate = calls(run, "tally_gate")[0][1]
        check(bad, f"{label}: the module's outcomes are empty", gate[1], {})
        check(bad, f"{label}: the unchanged source's outcome is the baseline", gate[2]["observation"], observation)
        candidates = calls(run, "build_inventory")[0][2]["candidates"]
        capture = calls(run, "end_session")[0][1][1]
        check(bad, f"{label}: the inventory has candidates", len(candidates) > 0, True)
        check(bad, f"{label}: the capture lists every candidate", len(capture["changes"]), len(candidates))
        check(bad, f"{label}: the report says the baseline did not hold and names the cause", {k: (run["document"] or {}).get(k) for k in ("complete", "baseline", "incomplete_cause")}, {"complete": False, "baseline": report[0], "incomplete_cause": report[1]})
    return bad
