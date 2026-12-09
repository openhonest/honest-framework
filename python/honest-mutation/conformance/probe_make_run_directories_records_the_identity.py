# scenario: make_run_directories records the identity of the directory it made
# inherits: hd=python/honest-mutation/honest-mutation.hd::make_run_directories -> feature=specs/features/honest-mutation.feature::make_run_directories records the identity of the directory it made
"""make_run_directories records the identity of the directory it made."""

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


def probe_make_run_directories_records_the_identity():
    bad = canonical()
    with tempfile.TemporaryDirectory() as tmp:
        c = campaign(tmp)
        record = json.load(open(c["directory"] + ".owner"))
        check(bad, "record", record, {"pid": os.getpid(), "started": "now", "directory": c["directory"], "identity": identity(c["directory"])})
        check(bad, "record mode", stat.S_IMODE(os.lstat(c["directory"] + ".owner").st_mode), 0o600)
        other = campaign(tmp, "11111111", make=False)
        os.mkdir(other["directory"])
        before = open(other["directory"] + ".owner").read()
        check(bad, "existing directory", [unit.make_run_directories(other), open(other["directory"] + ".owner").read()], [False, before])
    return bad
