# scenario: spawn_worker hands the lock to the worker and writes no lease
# inherits: hd=python/honest-mutation/honest-mutation.hd::spawn_worker -> feature=specs/features/honest-mutation.feature::spawn_worker hands the lock to the worker and writes no lease
"""spawn_worker hands the lock to the worker and writes no lease."""

import fcntl, json, os, pathlib, tempfile, time, types
import multiprocessing
import honest_mutation.run as unit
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


def probe_spawn_worker_hands_the_lock_to_the_worker_and_writes_n():
    bad = canonical()
    with tempfile.TemporaryDirectory() as tmp:
        copy = pathlib.Path(tmp, "honest-mutation-controller-x"); (copy / "src/honest_mutation").mkdir(parents=True)
        facts = {}
        class Proc:
            pid = 4242
            def __init__(self, *a, **k):
                self.given = (a, k)
            def start(self):
                facts["leases"] = len(list(copy.glob("lease-*.json")))
                facts["held_at_start"] = refused(copy / "held.lock", fcntl.LOCK_EX)
        class Ctx:
            Process = Proc
            def Pipe(self, duplex=False): return End(), End()
        real_file, real_mp = unit.__dict__["__file__"], unit.multiprocessing
        unit.multiprocessing = types.SimpleNamespace(get_context=lambda method: Ctx(), connection=real_mp.connection)
        unit.__dict__["__file__"] = str(copy / "src/honest_mutation/run.py")
        try:
            handle = unit.spawn_worker(str(tmp), "fx", 0, {"timeout_seconds": 5}, None, {})
        finally:
            unit.__dict__["__file__"] = real_file; unit.multiprocessing = real_mp
        check(bad, "a handle", handle is not None, True)
        last = handle["process"].given[1]["args"][-1] if handle else None
        check(bad, "the worker's last argument is an open file of the lock", type(last).__name__, "Connection")
        check(bad, "no lease at the start", facts.get("leases"), 0)
        check(bad, "an exclusive lock was refused at the start", facts.get("held_at_start"), True)
        check(bad, "no lease file after", sorted(p.name for p in copy.glob("lease-*.json")), [])
        check(bad, "the parent's own copy is closed", getattr(last, "closed", None), True)
    return bad
