# scenario: remove_run removes the record only after the directory
# inherits: hd=python/honest-mutation/honest-mutation.hd::remove_run -> feature=specs/features/honest-mutation.feature::remove_run removes the record only after the directory
"""remove_run removes the record only after the directory."""

import errno
import os
import sys
import tempfile

import honest_mutation.fixture_lifecycle as lifecycle
import honest_mutation.run as unit
from _run_scratch import campaign
from _support import canonical, check


def probe_remove_run_removes_the_record_only_after_the_direct():
    bad = canonical()
    with tempfile.TemporaryDirectory() as tmp:
        def make(token):
            c = campaign(tmp, token)
            os.makedirs(c["directory"] + "/data")
            return c
        state = lambda c: [os.path.lexists(c["directory"]), os.path.exists(c["directory"] + ".owner")]
        open(tmp + "/outside", "w").write("o")
        other, c = make("00000000"), make("11111111")
        check(bad, "removed", [unit.remove_run(c), state(c)], [True, [False, False]])
        c = make("22222222")
        os.makedirs(c["directory"] + "/data/x")
        os.chmod(c["directory"] + "/data", 0o500)
        try:
            check(bad, "directory kept keeps record", [unit.remove_run(c), state(c)], [False, [True, True]])
        finally:
            os.chmod(c["directory"] + "/data", 0o700)
        c = make("33333333")
        at_unlink = []

        def refuse_record_unlink(frame, event, function):
            if event == "c_call" and function is os.unlink and frame.f_code is lifecycle.delete_recorded.__code__:
                at_unlink.append(state(c))
                raise PermissionError(errno.EACCES, "fixture refused owner record unlink")

        previous = sys.getprofile()
        sys.setprofile(refuse_record_unlink)
        try:
            removed = unit.remove_run(c)
        finally:
            sys.setprofile(previous)
        check(bad, "record unlink follows directory removal", at_unlink, [[False, True]])
        check(bad, "record cannot be removed", [removed, state(c)], [False, [False, True]])
        c = make("44444444")
        os.symlink(tmp + "/outside", c["directory"] + "/link")
        check(bad, "link inside leaves its target", [unit.remove_run(c), os.path.exists(tmp + "/outside")], [True, True])
        c = make("55555555")
        os.rename(c["directory"], c["directory"] + ".aside")
        os.symlink(other["directory"], c["directory"])
        check(bad, "directory is a link", [unit.remove_run(c), state(c), os.path.isdir(other["directory"] + "/data")], [False, [True, True], True])
        check(bad, "other run unchanged", state(other), [True, True])
    return bad
