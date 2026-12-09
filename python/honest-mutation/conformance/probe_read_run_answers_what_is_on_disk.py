# scenario: read_run answers what is on disk for a run
# inherits: hd=python/honest-mutation/honest-mutation.hd::read_run -> feature=specs/features/honest-mutation.feature::read_run answers what is on disk for a run
"""read_run answers what is on disk for a run."""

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


def probe_read_run_answers_what_is_on_disk():
    bad = canonical()
    with tempfile.TemporaryDirectory() as tmp:
        c = campaign(tmp)
        before = snapshot(tmp)
        seen = unit.read_run(c["directory"])
        check(bad, "who", [seen["uid"], seen["pid"]], [os.geteuid(), os.getpid()])
        check(bad, "base", seen["base"], {"is_directory": True, "owner": os.geteuid(), "mode": 0o700})
        check(bad, "entry", seen["entry"], {"present": True, "is_directory": True, "owner": os.geteuid(), "identity": identity(c["directory"])})
        check(bad, "record", [seen["record_present"], seen["record"]], [True, {"pid": os.getpid(), "directory": c["directory"], "identity": identity(c["directory"])}])
        check(bad, "unchanged", snapshot(tmp), before)
        os.mkdir(c["directory"] + "/job-89abcdef")
        open(c["directory"] + "/job-11111111.owner", "w").close()
        check(bad, "job entries", sorted(unit.read_run(c["directory"])["job_entries"]), ["job-11111111.owner", "job-89abcdef"])
        check(bad, "no job entries when absent", unit.read_run(c["directory"] + "x")["job_entries"], [])
        gone = campaign(tmp, "11111111", make=False)
        check(bad, "gone", unit.read_run(gone["directory"])["entry"], {"present": False, "is_directory": False, "owner": None, "identity": None})
        os.rename(gone["directory"] + ".owner", gone["directory"] + ".moved")
        os.symlink(gone["directory"] + ".moved", gone["directory"] + ".owner")
        seen = unit.read_run(gone["directory"])
        check(bad, "linked record", [seen["record_present"], seen["record"]], [True, None])
    return bad
