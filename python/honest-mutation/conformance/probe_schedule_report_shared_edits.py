"""Exercise grouped execution and evidence through the guarded scheduler."""

import json

from probe_schedule_report_no_cluster import calls, check, commands, run


def probe_schedule_report_shared_edits():
    bad = []
    seen = run(
        bad,
        "shared candidate",
        ["fx", "--evidence-report=r.json"],
        inject={"mutate_source": {"do": "duplicate_first_candidate", "nth": 1}},
    )
    check(bad, "database programs", commands(seen), [])
    check(bad, "baseline and one edit submitted", [entry["job"]["position"] for entry in calls(seen, "send_job")], [-1, 0])
    report = json.loads(seen["report"] or "{}")
    entries = report.get("entries", [])
    check(bad, "both candidate positions share the run", [entry["shared_run"] for entry in entries], [0, 0])
    check(bad, "the first job supplied both observations", len({(entry["observation"], entry["cause"]) for entry in entries}), 1)
    check(bad, "report complete with distinct operator identities", report.get("complete"), True)
    return bad
