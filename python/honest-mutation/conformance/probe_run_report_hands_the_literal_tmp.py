# scenario: run_report hands the literal /tmp to schedule_report as run_parent
# inherits: hd=python/honest-mutation/honest-mutation.hd::run_report -> feature=specs/features/honest-mutation.feature::run_report hands the literal /tmp to schedule_report as run_parent
"""run_report hands the literal /tmp to schedule_report as run_parent."""

import os

import honest_mutation.run as unit
from _support import BOUNDS, SCHEDULE, canonical, check, missing


def probe_run_report_hands_the_literal_tmp():
    bad = canonical() + missing("schedule_report", SCHEDULE)
    if bad:
        return bad
    seen, real = [], unit.schedule_report
    saved = {key: os.environ.get(key) for key in ("TMPDIR", "HONEST_RUN_PARENT")}
    unit.schedule_report = lambda *args: seen.append(args) or 0
    try:
        for value in ("/nowhere/a", "/nowhere/b"):
            os.environ.update(TMPDIR=value, HONEST_RUN_PARENT=value)
            unit.run_report(["fx"], "/nowhere/root", BOUNDS, 2)
    finally:
        unit.schedule_report = real
        for key, value in saved.items():
            os.environ.pop(key, None) if value is None else os.environ.__setitem__(key, value)
    check(bad, "run_parent handed", [args[6] for args in seen], ["/tmp", "/tmp"])
    return bad
