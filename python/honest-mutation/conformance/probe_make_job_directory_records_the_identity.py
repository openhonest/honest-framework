# scenario: make_job_directory records the identity of the directory it made
# inherits: hd=python/honest-mutation/honest-mutation.hd::make_job_directory -> feature=specs/features/honest-mutation.feature::make_job_directory records the identity of the directory it made -> test=python/honest-mutation/conformance/probe_make_job_directory_records_the_identity.py::probe_make_job_directory_records_the_identity
"""make_job_directory records the identity of the directory it made."""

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

TOKENS = {"name": "0123456789abcdef", "password": "5e" * 16, "directory": "89abcdef"}


def job(cluster, token="89abcdef", make=True):
    fixture = unit.begin_fixture_prepare(cluster, {**TOKENS, "directory": token})["fixture"]
    if make:
        unit.make_job_directory(fixture)
    return fixture


def keep(path):
    os.makedirs(path, exist_ok=True)
    open(os.path.join(path, "keep"), "w").write("keep")


def probe_make_job_directory_records_the_identity():
    bad = canonical()
    with tempfile.TemporaryDirectory() as tmp:
        c = campaign(tmp)
        f = job(c)
        record = f["directory"] + ".owner"
        found = (json.load(open(record)), stat.S_IMODE(os.lstat(record).st_mode)) if os.path.isfile(record) else None
        check(bad, "record", found, ({"directory": f["directory"], "identity": identity(f["directory"])}, 0o600))
        other = job(c, "11111111", make=False)
        os.mkdir(other["directory"])
        check(bad, "existing directory", [unit.make_job_directory(other), os.path.lexists(other["directory"] + ".owner")], [False, False])
    return bad
