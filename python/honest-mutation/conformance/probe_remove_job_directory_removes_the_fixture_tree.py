# scenario: remove_job_directory removes the fixture tree and nothing else
# inherits: hd=python/honest-mutation/honest-mutation.hd::remove_job_directory -> feature=specs/features/honest-mutation.feature::remove_job_directory removes the fixture tree and nothing else -> test=python/honest-mutation/conformance/probe_remove_job_directory_removes_the_fixture_tree.py::probe_remove_job_directory_removes_the_fixture_tree
"""remove_job_directory removes the fixture tree and nothing else."""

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


def probe_remove_job_directory_removes_the_fixture_tree():
    bad = canonical()
    with tempfile.TemporaryDirectory() as tmp:
        c = campaign(tmp)
        open(tmp + "/outside", "w").write("o")
        other, f = job(c, "00000000"), job(c, "11111111")
        os.makedirs(f["directory"] + "/a/b")
        os.symlink(tmp + "/outside", f["directory"] + "/a/link")
        answer = unit.remove_job_directory(f)
        check(bad, "tree gone", [answer, os.path.lexists(f["directory"]), open(tmp + "/outside").read(), os.path.isdir(other["directory"])], [True, False, "o", True])
        f = job(c, "22222222")
        os.makedirs(f["directory"] + "/a/b")
        os.chmod(f["directory"] + "/a", 0o500)
        try:
            check(bad, "cannot be removed", [unit.remove_job_directory(f), os.path.isdir(f["directory"])], [False, True])
        finally:
            os.chmod(f["directory"] + "/a", 0o700)
        f = job(c, "33333333")
        os.rename(f["directory"], f["directory"] + ".moved")
        os.symlink(other["directory"], f["directory"])
        check(bad, "a link", [unit.remove_job_directory(f), os.path.islink(f["directory"]), os.path.isdir(other["directory"])], [False, True, True])
    return bad
