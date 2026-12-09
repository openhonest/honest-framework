# scenario: schedule_report performs the listed actions in order and reaps every spawned worker
# inherits: hd=python/honest-mutation/honest-mutation.hd::schedule_report -> feature=specs/features/honest-mutation.feature::schedule_report performs the listed actions in order and reaps every spawned worker -> test=python/honest-mutation/conformance/probe_schedule_report_performs_the_listed_actions_and_reaps_every_worker.py::probe_schedule_report_performs_the_listed_actions_and_reaps_every_worker
"""schedule_report performs the listed actions in order and reaps every spawned worker."""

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


def effects_by_schedule(run):
    found, current = [], None
    for name, args, answer in run["log"]:
        match name:
            case "start_schedule" | "advance_schedule":
                current = {"actions": [(action["kind"], action["worker"]) for action in (answer["actions"] if name == "advance_schedule" else answer["actions"])], "done": []}
                found.append(current)
            case "spawn" | "send" | "kill" | "reap":
                current["done"].append((name, args[0]))
    return found


def probe_schedule_report_performs_the_listed_actions_and_reaps_every_worker():
    bad = canonical()
    run = run_in_tree(REPORT, ALL_CAUGHT)
    check(bad, "no failure", run["raised"], None)
    schedules = effects_by_schedule(run)
    check(bad, "schedules were listed", len(schedules) >= 4, True)
    for number, schedule in enumerate(schedules):
        check(bad, f"schedule {number}: exactly the listed actions, in order", schedule["done"], schedule["actions"])
    check(bad, "workers were spawned", len(run["spawned"]) >= 3, True)
    check(bad, "every spawned worker was reaped once", sorted(id(h) for h in run["reaped"]), sorted(id(h) for h in run["spawned"]))
    failed = run_in_tree(REPORT, ALL_CAUGHT, advance_raises=True)
    check(bad, "the failure is not handled", type(failed["raised"]).__name__, "RuntimeError")
    check(bad, "workers were spawned before it", len(failed["spawned"]) >= 1, True)
    check(bad, "every spawned worker was reaped once on this way out too", sorted(id(h) for h in failed["reaped"]), sorted(id(h) for h in failed["spawned"]))
    check(bad, "the session did not end", calls(failed, "end_session"), [])
    check(bad, "the incomplete placeholder report stays", (failed["document"] or {}).get("complete"), False)
    check(bad, "and says why", (failed["document"] or {}).get("incomplete_cause"), "interrupted")
    return bad
