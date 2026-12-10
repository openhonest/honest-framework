# scenario: schedule_report builds the whole inventory before it runs the unchanged source
# inherits: hd=python/honest-mutation/honest-mutation.hd::schedule_report -> feature=specs/features/honest-mutation.feature::schedule_report builds the whole inventory before it runs the unchanged source -> test=python/honest-mutation/conformance/probe_schedule_report_builds_the_inventory_before_the_unchanged_source.py::probe_schedule_report_builds_the_inventory_before_the_unchanged_source
"""schedule_report builds the whole inventory before it runs the unchanged source."""

import contextlib
import json
import pathlib
import tempfile

from _support import canonical, check, drive_report, report_tree

REPORT = ["--evidence-report=out.json", "x"]
PLAIN = ["x"]
# The return-1 source yields two number shifts and one statement removal.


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


def probe_schedule_report_builds_the_inventory_before_the_unchanged_source():
    bad = canonical()
    run = run_in_tree(REPORT, ALL_CAUGHT)
    order = names(run)
    sends = [entry[1][1] for entry in calls(run, "send")]
    check(bad, "no failure", run["raised"], None)
    check(bad, "sources, changes and inventory come first, in that order", order[:4], ["read_sources", "read_changes", "build_inventory", "start_schedule"])
    check(bad, "the unchanged source runs first, then each change", sends, [-1, 0, 1, 2])
    sources, changes = calls(run, "read_sources")[0], calls(run, "read_changes")[0]
    inventory = calls(run, "build_inventory")[0]
    check(bad, "the selector's module and no part of a file name", sources[1][1:], ("x", None))
    check(bad, "read_changes is asked about the sources read", changes[1][0] is sources[2], True)
    check(bad, "the inventory is built from those sources and changes", (inventory[1][0] is sources[2], inventory[1][1] is changes[2]), (True, True))
    starts = calls(run, "start_schedule")
    check(bad, "two schedules: the unchanged source, then the inventory's jobs", ([job["position"] for job in starts[0][1][0]], starts[1][1][0] is inventory[2]["jobs"]), ([-1], True))
    first_change = next(i for i, entry in enumerate(run["log"]) if entry[0] == "send" and entry[1][1] == 0)
    check(bad, "the other jobs run only after the unchanged source was reaped", names(run)[:first_change].count("reap") >= 1 and order.index("start_schedule", 4) < first_change, True)
    gate = calls(run, "tally_gate")
    check(bad, "tallied once, after every job", (len(gate), order.index("tally_gate") > max(i for i, n in enumerate(order) if n == "send")), (1, True))
    check(bad, "the unchanged source's outcome is the baseline", gate[0][1][2], {"observation": "survived", "cause": None})
    check(bad, "the outcomes are those of the changes", sorted(gate[0][1][1]), [0, 1, 2])
    check(bad, "printed after the tally, from the tally", (order.index("print_module") > order.index("tally_gate"), calls(run, "print_module")[0][1][2] is gate[0][2]), (True, True))
    return bad
