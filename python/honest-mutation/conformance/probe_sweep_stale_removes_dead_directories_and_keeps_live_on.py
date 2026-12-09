# scenario: sweep_stale removes dead directories and keeps live ones
# inherits: hd=python/honest-mutation/honest-mutation.hd::sweep_stale -> feature=specs/features/honest-mutation.feature::sweep_stale removes dead directories and keeps live ones
"""sweep_stale removes dead directories and keeps live ones."""

import fcntl, json, os, pathlib, signal, subprocess, sys, tempfile, time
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


def probe_sweep_stale_removes_dead_directories_and_keeps_live_on():
    bad = canonical()
    with tempfile.TemporaryDirectory() as tmp:
        base = pathlib.Path(tmp)
        pid, start = ended(); me = unit.read_owner()
        def make(name, owner, workers=()):
            d = base / name; d.mkdir(); (d / "owner.json").write_text(json.dumps(owner))
            for w in workers: (d / f"worker-{w['pid']}.json").write_text(json.dumps(w))
        dead = {"pid": pid, "start": start}
        make("honest-mutation-job-1", dead); make("honest-mutation-controller-a", dead); make("honest-mutation-job-2", me); make("honest-mutation-controller-b", dead, [me])
        make("honest-mutation-controller-c", dead); (base / "honest-mutation-controller-c/lease-aa.json").write_text(json.dumps({"expires": time.time() + 600}))
        make("honest-mutation-controller-d", dead); (base / "honest-mutation-controller-d/lease-bb.json").write_text(json.dumps({"expires": time.time() - 600}))
        make("honest-mutation-controller-e", dead); (base / "honest-mutation-controller-e/held.lock").write_text("")
        make("honest-mutation-controller-f", dead); (base / "honest-mutation-controller-f/held.lock").write_text("")
        holder = os.open(base / "honest-mutation-controller-e/held.lock", os.O_RDONLY)
        fcntl.flock(holder, fcntl.LOCK_SH)
        try:
            # e holds a lock and no lease; f has a lock file nobody holds and is as dead as a, so it goes with the three.
            check(bad, "count", unit.sweep_stale(str(base)), 4)
            check(bad, "left", sorted(os.listdir(base)), ["honest-mutation-controller-b", "honest-mutation-controller-c", "honest-mutation-controller-e", "honest-mutation-job-2"])
        finally:
            os.close(holder)
    return bad
