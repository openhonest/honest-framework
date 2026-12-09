# scenario: run_report hands PATH to schedule_report as search_path
# inherits: hd=python/honest-mutation/honest-mutation.hd::run_report -> feature=specs/features/honest-mutation.feature::run_report hands PATH to schedule_report as search_path
"""run_report hands PATH to schedule_report as search_path."""

import json, os, pathlib, shutil, stat, subprocess, sys, tempfile, time
import honest_mutation.run as unit
from _support import canonical

def check(bad, label, got, expect):
    if got != expect:
        bad.append(f"{label}: got {got!r}, expected {expect!r}")


def probe_run_report_hands_path_to_schedule_report_as_search():
    bad, seen = canonical(), []
    real, before = unit.schedule_report, os.environ.get("PATH")
    unit.schedule_report = lambda *args, **kw: seen.append((args, kw)) or 0
    try:
        for value in ("/a:/b", "", None):
            os.environ.pop("PATH", None) if value is None else os.environ.__setitem__("PATH", value)
            unit.run_report(["fx"], "/r", {}, 2)
    finally:
        unit.schedule_report = real
        os.environ.pop("PATH", None) if before is None else os.environ.__setitem__("PATH", before)
    check(bad, "search_path", [(a[4] if len(a) > 4 else k.get("search_path", "not handed")) for a, k in seen], ["/a:/b", "", None])
    return bad
