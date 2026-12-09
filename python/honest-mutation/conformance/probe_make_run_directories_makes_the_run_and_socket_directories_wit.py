# scenario: make_run_directories makes the run and socket directories with mode 0700
# inherits: hd=python/honest-mutation/honest-mutation.hd::make_run_directories -> feature=specs/features/honest-mutation.feature::make_run_directories makes the run and socket directories with mode 0700
"""make_run_directories makes the run and socket directories with mode 0700."""

import contextlib
import io
import json
import os
import stat
import sys
import tempfile

import honest_mutation.run as unit
from _run_scratch import campaign, identity, snapshot
from _support import canonical, check


def probe_make_run_directories_makes_the_run_and_socket_directories_wit():
    bad = canonical()
    for mask in (0o000, 0o277):
        with tempfile.TemporaryDirectory() as tmp:
            c = campaign(tmp, make=False)
            old = os.umask(mask)
            try:
                made = unit.make_run_directories(c)
            finally:
                os.umask(old)
            mode = lambda path: stat.S_IMODE(os.lstat(path).st_mode)
            check(bad, f"made under {mask:o}", [made, mode(c["directory"]), mode(c["socket"])], [True, 0o700, 0o700])
            check(bad, "again", unit.make_run_directories(c), False)
    return bad
