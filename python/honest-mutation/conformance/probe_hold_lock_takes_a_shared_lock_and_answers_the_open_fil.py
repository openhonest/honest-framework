# scenario: hold_lock takes a shared lock and answers the open file
# inherits: hd=python/honest-mutation/honest-mutation.hd::hold_lock -> feature=specs/features/honest-mutation.feature::hold_lock takes a shared lock and answers the open file
"""hold_lock takes a shared lock and answers the open file."""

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


def probe_hold_lock_takes_a_shared_lock_and_answers_the_open_fil():
    bad = canonical()
    with tempfile.TemporaryDirectory() as tmp:
        got = unit.hold_lock(tmp)
        check(bad, "an open file", type(got).__name__, "Connection")
        path = pathlib.Path(tmp, "held.lock")
        check(bad, "the lock file exists", path.exists(), True)
        check(bad, "mode 0600", oct(path.stat().st_mode & 0o777), "0o600")
        check(bad, "an exclusive lock is refused without waiting", refused(path, fcntl.LOCK_EX), True)
        check(bad, "a shared lock is granted to a third", refused(path, fcntl.LOCK_SH), False)
        got.close()
        check(bad, "the lock is free once the answer is closed", refused(path, fcntl.LOCK_EX), False)
        again = unit.hold_lock(tmp)
        check(bad, "a second call on the same directory is granted too", type(again).__name__, "Connection")
        again.close()
    return bad
