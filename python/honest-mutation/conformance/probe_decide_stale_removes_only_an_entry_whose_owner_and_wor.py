# scenario: decide_stale removes only an entry whose owner and workers are all gone
# inherits: hd=python/honest-mutation/honest-mutation.hd::decide_stale -> feature=specs/features/honest-mutation.feature::decide_stale removes only an entry whose owner and workers are all gone
"""decide_stale removes only an entry whose owner and workers are all gone."""

import json, os, pathlib, signal, subprocess, sys, tempfile
import honest_mutation.run as unit
from _support import canonical

def check(bad, label, got, expect):
    if got != expect:
        bad.append(f"{label}: got {got!r}, expected {expect!r}")

def ended():
    child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
    start = unit.process_start(child.pid)
    child.kill(); child.wait()
    return child.pid, start


def probe_decide_stale_removes_only_an_entry_whose_owner_and_wor():
    bad = canonical()
    def claim(path, pid, start, workers=(), mine=True, leases=(), held=False):
        return {"path": path, "kind": "job", "mine": mine, "owner": {"pid": pid, "start": start}, "workers": [{"pid": w, "start": s} for w, s in workers], "leases": list(leases), "held": held}
    claims = [claim("live", 1, "t"), claim("ended", 2, "t"), claim("unknown", 3, "t"), claim("reused", 4, "old"), claim("ended-live-worker", 2, "t", [(1, "t")]),
              claim("ended-dead-worker", 2, "t", [(2, "t")]), claim("not-mine", 2, "t", mine=False), claim("no-record", 5, None), claim("ended-unexpired-lease", 2, "t", leases=[150.0]), claim("ended-expired-lease", 2, "t", leases=[50.0]), claim("ended-mixed-leases", 2, "t", leases=[50.0, 150.0]), claim("ended-held", 2, "t", held=True), claim("ended-held-expired-lease", 2, "t", leases=[50.0], held=True), claim("ended-dead-worker-held", 2, "t", [(2, "t")], held=True)]
    starts = {"1": "t", "2": "", "3": None, "4": "new", "5": "x"}
    check(bad, "doomed", unit.decide_stale(claims, starts, 100.0), ["ended", "reused", "ended-dead-worker", "ended-expired-lease"])
    return bad
