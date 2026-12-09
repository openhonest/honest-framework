# scenario: remove_run keeps a run while any job entry remains in it
# inherits: hd=python/honest-mutation/honest-mutation.hd::removal_verdict -> feature=specs/features/honest-mutation.feature::remove_run keeps a run while any job entry remains in it -> test=python/honest-mutation/conformance/probe_remove_run_keeps_a_run_while_a_job_entry_remains.py::probe_remove_run_keeps_a_run_while_a_job_entry_remains
"""remove_run keeps a run while any job entry remains in it."""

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


def probe_remove_run_keeps_a_run_while_a_job_entry_remains():
    bad = canonical()
    attempted, watching = [], []
    sys.addaudithook(lambda event, args: attempted.append((event, args[0])) if watching and event in ("os.remove", "os.rmdir", "shutil.rmtree") else None)

    def without_record(c):
        f = job(c, make=False)
        keep(f["directory"])
        return f, unit.remove_job_directory(f)

    def replaced(c):
        f = job(c)
        os.rename(f["directory"], c["directory"] + "/moved-aside")
        keep(f["directory"])
        return f, unit.remove_job_directory(f)

    def record_alone(c):
        open(c["directory"] + "/job-89abcdef.owner", "w").write("{}")
        return None, None

    def linked(c):
        os.symlink("data", c["directory"] + "/job-89abcdef")
        return None, None

    def unlisted(c):
        os.chmod(c["directory"], 0o300)
        return None, None

    for label, arrange in (("no record", without_record), ("identity differs", replaced), ("record alone", record_alone), ("link", linked), ("cannot be listed", unlisted)):
        with tempfile.TemporaryDirectory() as tmp:
            c = campaign(tmp)
            _, job_answer = arrange(c)
            if job_answer is not None:
                check(bad, f"{label}: job refused", job_answer, False)
            before = snapshot(c["directory"]) if label != "cannot be listed" else None
            attempted.clear()
            watching.append(True)
            answer = unit.remove_run(c)
            watching.clear()
            after = snapshot(c["directory"]) if before is not None else None
            check(bad, f"{label}: run kept", [answer, attempted, after == before, os.path.isdir(c["directory"]), os.path.isfile(c["directory"] + ".owner")], [False, [], True, True, True])
            progress = unit.advance_cluster_stop(unit.begin_cluster_stop(c), unit.effect_answer(True))
            progress = unit.advance_cluster_stop(progress, unit.effect_answer(answer))
            check(bad, f"{label}: then the notice", progress["step"], "print_retained")
            written = io.StringIO()
            with contextlib.redirect_stderr(written):
                unit.print_retained(c)
            d = c["directory"]
            check(bad, f"{label}: notice", written.getvalue(), f"mutate: PostgreSQL cluster cleanup is incomplete: run directory {d} and owner record {d}.owner are kept. Stop any server on {d}/data, remove the directory, then the record.\n")
            if os.path.isdir(d):
                os.chmod(d, 0o700)
    with tempfile.TemporaryDirectory() as tmp:
        c = campaign(tmp)
        jobs = [job(c, token) for token in ("11111111", "22222222")]
        check(bad, "normal cleanup", [[unit.remove_job_directory(f) for f in jobs], unit.remove_run(c), os.path.lexists(c["directory"]), os.path.lexists(c["directory"] + ".owner")], [[True, True], True, False, False])
    return bad
