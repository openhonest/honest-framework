# scenario: read_claims lists only readable entries of the two kinds
# inherits: hd=python/honest-mutation/honest-mutation.hd::read_claims -> feature=specs/features/honest-mutation.feature::read_claims lists only readable entries of the two kinds
"""read_claims lists only readable entries of the two kinds."""

import fcntl, json, os, pathlib, signal, subprocess, sys, tempfile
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


def probe_read_claims_lists_only_readable_entries_of_the_two_kin():
    bad = canonical()
    with tempfile.TemporaryDirectory() as tmp:
        base = pathlib.Path(tmp)
        (base / "honest-mutation-job-1").mkdir(); (base / "honest-mutation-job-1/owner.json").write_text(json.dumps({"pid": 1, "start": "a"}))
        c = base / "honest-mutation-controller-z"; c.mkdir(); (c / "owner.json").write_text(json.dumps({"pid": 2, "start": "b"})); (c / "worker-3.json").write_text(json.dumps({"pid": 3, "start": "c"})); (c / "lease-ab.json").write_text(json.dumps({"expires": 12.5}))
        (base / "honest-mutation-job-9").mkdir()
        (base / "honest-mutation-job-8").mkdir(); (base / "honest-mutation-job-8/owner.json").write_text("not json")
        (base / "elsewhere").mkdir(); (base / "elsewhere/owner.json").write_text(json.dumps({"pid": 1, "start": "a"}))
        os.symlink(base / "elsewhere", base / "honest-mutation-job-7")
        for name in ("w", "y"):
            d = base / f"honest-mutation-controller-{name}"; d.mkdir(); (d / "owner.json").write_text(json.dumps({"pid": 2, "start": "b"})); (d / "held.lock").write_text("")
        holder = os.open(base / "honest-mutation-controller-y/held.lock", os.O_RDONLY)
        fcntl.flock(holder, fcntl.LOCK_SH)
        try:
            got = unit.read_claims(str(base))
        finally:
            os.close(holder)
        check(bad, "paths", [row["path"] for row in got], [str(base / f"honest-mutation-controller-{n}") for n in "wyz"] + [str(base / "honest-mutation-job-1")])
        check(bad, "kinds", [row["kind"] for row in got], ["controller", "controller", "controller", "job"])
        check(bad, "mine", [row["mine"] for row in got], [True, True, True, True])
        check(bad, "workers", [row["workers"] for row in got], [[], [], [{"pid": 3, "start": "c"}], []])
        check(bad, "leases", [row["leases"] for row in got], [[], [], [12.5], []])
        check(bad, "held: a free lock file, a held one, no lock file, a job", [row["held"] for row in got], [False, True, False, False])
        check(bad, "held again once the holder closed", [row["held"] for row in unit.read_claims(str(base))], [False, False, False, False])
    return bad
