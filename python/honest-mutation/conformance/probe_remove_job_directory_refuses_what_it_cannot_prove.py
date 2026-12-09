# scenario: remove_job_directory refuses what it cannot prove before it removes anything
# inherits: hd=python/honest-mutation/honest-mutation.hd::remove_job_directory -> feature=specs/features/honest-mutation.feature::remove_job_directory refuses what it cannot prove before it removes anything
"""remove_job_directory refuses what it cannot prove before it removes anything."""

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


def probe_remove_job_directory_refuses_what_it_cannot_prove():
    bad = canonical()
    attempted, watching = [], []
    sys.addaudithook(lambda event, args: attempted.append((event, args[0])) if watching and event in ("os.remove", "os.rmdir", "shutil.rmtree") else None)

    def refused(label, tmp, fixture):
        before = snapshot(tmp)
        attempted.clear()
        watching.append(True)
        answer = unit.remove_job_directory(fixture)
        watching.clear()
        check(bad, label, [answer, attempted, snapshot(tmp) == before], [False, [], True])

    with tempfile.TemporaryDirectory() as tmp:
        c = campaign(tmp)
        f = job(c, "11111111", make=False)
        keep(f["directory"])
        unit.make_job_directory(f)
        refused("existed before the job", tmp, f)
        f = job(c, "22222222")
        os.rename(f["directory"], f["directory"] + ".moved")
        keep(f["directory"])
        refused("replaced after it was made", tmp, f)
        f = job(c, "33333333")
        os.rename(f["directory"], f["directory"] + ".moved")
        os.symlink(f["directory"] + ".moved", f["directory"])
        refused("a link to the made directory", tmp, f)
        f = job(c, "44444444")
        keep(f["directory"] + "/inner")
        refused("deeper than the job directory", tmp, {**f, "directory": f["directory"] + "/inner"})
        outside = os.path.realpath(tmp) + "/job-55555555"
        keep(outside)
        refused("outside the run", tmp, {**f, "directory": outside})
        keep(c["directory"] + "/data")
        refused("another name in the run", tmp, {**f, "directory": c["directory"] + "/data"})
        stray = os.path.realpath(tmp) + "/stray"
        keep(stray + "/job-66666666")
        refused("a run that is not this campaign's", tmp, {**f, "directory": stray + "/job-66666666"})
        f = job(c, "77777777")
        open(f["directory"] + ".owner", "w").write(json.dumps({"directory": c["directory"], "identity": identity(f["directory"])}))
        refused("record naming another directory", tmp, f)
    return bad
