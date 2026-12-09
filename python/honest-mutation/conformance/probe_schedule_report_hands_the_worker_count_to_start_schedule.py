# scenario: schedule_report hands the supplied worker count to start_schedule unchanged
# inherits: hd=python/honest-mutation/honest-mutation.hd::schedule_report -> feature=specs/features/honest-mutation.feature::schedule_report hands the supplied worker count to start_schedule unchanged -> test=python/honest-mutation/conformance/probe_schedule_report_hands_the_worker_count_to_start_schedule.py::probe_schedule_report_hands_the_worker_count_to_start_schedule
"""schedule_report hands the supplied worker count to start_schedule unchanged."""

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


def probe_schedule_report_hands_the_worker_count_to_start_schedule():
    bad = canonical()
    for count in (1, 3, 5):
        run = run_in_tree(REPORT, ALL_CAUGHT, workers=count)
        given = [entry[1][1] for entry in calls(run, "start_schedule")]
        check(bad, f"{count} workers: every start_schedule call", given, [count] * len(given))
        check(bad, f"{count} workers: the unchanged source and the changes each started one", len(given), 2)
    return bad
