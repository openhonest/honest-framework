# scenario: hold_lock answers NOTHING when the lock cannot be taken
# inherits: hd=python/honest-mutation/honest-mutation.hd::hold_lock -> feature=specs/features/honest-mutation.feature::hold_lock answers NOTHING when the lock cannot be taken
"""hold_lock answers NOTHING when the lock cannot be taken."""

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


def descriptors():
    return sorted(os.listdir("/dev/fd"))


def probe_hold_lock_answers_nothing_when_the_lock_cannot_be_take():
    bad = canonical()
    with tempfile.TemporaryDirectory() as tmp:
        start = len(descriptors())
        pathlib.Path(tmp, "held.lock").write_text("")
        blocker = os.open(pathlib.Path(tmp, "held.lock"), os.O_RDONLY); fcntl.flock(blocker, fcntl.LOCK_EX)
        try:
            blocked = len(descriptors())
            check(bad, "lock held exclusively elsewhere", unit.hold_lock(tmp), None)
            check(bad, "no descriptor left open by the refusal", len(descriptors()), blocked)
        finally:
            os.close(blocker)
        check(bad, "a directory that does not exist", unit.hold_lock(os.path.join(tmp, "absent")), None)
        real_fcntl = worker.fcntl
        worker.fcntl = None
        try:
            fresh = pathlib.Path(tmp, "fresh"); fresh.mkdir()
            check(bad, "a platform with no whole-file lock", unit.hold_lock(str(fresh)), None)
            check(bad, "and no lock file made there", sorted(os.listdir(fresh)), [])
        finally:
            worker.fcntl = real_fcntl
        check(bad, "no descriptor left open overall", len(descriptors()), start)
    return bad
