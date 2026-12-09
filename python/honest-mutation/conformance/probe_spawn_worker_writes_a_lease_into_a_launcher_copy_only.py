# scenario: spawn_worker writes a lease into a launcher copy only when it cannot take the lock
# inherits: hd=python/honest-mutation/honest-mutation.hd::spawn_worker -> feature=specs/features/honest-mutation.feature::spawn_worker writes a lease into a launcher copy only when it cannot take the lock
"""spawn_worker writes a lease into a launcher copy only when it cannot take the lock."""

import fcntl, json, os, pathlib, tempfile, time, types
import multiprocessing
import honest_mutation.run as unit
import honest_mutation.worker as worker
from _support import canonical

def check(bad, label, got, expect):
    if got != expect:
        bad.append(f"{label}: got {got!r}, expected {expect!r}")

def refused(path, kind):
    probe = os.open(path, os.O_RDONLY)
    try:
        fcntl.flock(probe, kind | fcntl.LOCK_NB)
        return False
    except BlockingIOError:
        return True
    finally:
        os.close(probe)


class End:
    def close(self):
        self.closed = True


def run_spawn(tmp, copy, file, leases_at_start):
    class Proc:
        pid = 4242
        def __init__(self, *a, **k):
            self.given = (a, k)
        def start(self):
            leases_at_start.append(len(list(pathlib.Path(copy).glob("lease-*.json"))))
    class Ctx:
        Process = Proc
        def Pipe(self, duplex=False): return End(), End()
    real_file, real_mp = unit.__dict__["__file__"], unit.multiprocessing
    unit.multiprocessing = types.SimpleNamespace(get_context=lambda method: Ctx(), connection=real_mp.connection)
    unit.__dict__["__file__"] = file
    try:
        handle = unit.spawn_worker(str(tmp), "fx", 0, {"timeout_seconds": 5}, None, {})
        return handle, handle["process"].given[1]["args"][-1] if handle else "no handle"
    finally:
        unit.__dict__["__file__"] = real_file; unit.multiprocessing = real_mp


def probe_spawn_worker_writes_a_lease_into_a_launcher_copy_only():
    bad = canonical()
    with tempfile.TemporaryDirectory() as tmp:
        copy = pathlib.Path(tmp, "honest-mutation-controller-x"); (copy / "src/honest_mutation").mkdir(parents=True)
        file = str(copy / "src/honest_mutation/run.py")
        (copy / "held.lock").write_text("")
        blocker = os.open(copy / "held.lock", os.O_RDONLY); fcntl.flock(blocker, fcntl.LOCK_EX)
        seen = []; before = time.time()
        try:
            handle, last = run_spawn(tmp, copy, file, seen)
        finally:
            os.close(blocker)
        leases = sorted(copy.glob("lease-*.json"))
        check(bad, "refused: a handle", handle is not None, True)
        check(bad, "refused: one lease existed at the start", seen, [1])
        check(bad, "refused: one lease file", len(leases), 1)
        expires = json.loads(leases[0].read_text())["expires"] if leases else 0
        check(bad, "refused: expiry 60 seconds ahead", before + 59 <= expires <= time.time() + 61, True)
        check(bad, "refused: the worker is handed NOTHING", last, None)
        for lease in leases: lease.unlink()
        real_fcntl, seen = worker.fcntl, []
        worker.fcntl = None
        try:
            handle, last = run_spawn(tmp, copy, file, seen)
        finally:
            worker.fcntl = real_fcntl
        check(bad, "no lock on the platform: one lease existed at the start", seen, [1])
        check(bad, "no lock on the platform: the worker is handed NOTHING", last, None)
        for lease in copy.glob("lease-*.json"): lease.unlink()
        outside = pathlib.Path(tmp, "plain/src/honest_mutation"); outside.mkdir(parents=True)
        seen = []
        handle, last = run_spawn(tmp, copy, str(outside / "run.py"), seen)
        check(bad, "outside a launcher copy: no lease at the start", seen, [0])
        check(bad, "outside a launcher copy: no lease or lock file in the plain tree", sorted(p.name for p in pathlib.Path(tmp, "plain").rglob("*") if p.is_file()), [])
        check(bad, "outside a launcher copy: the worker is handed NOTHING", last, None)
    return bad
