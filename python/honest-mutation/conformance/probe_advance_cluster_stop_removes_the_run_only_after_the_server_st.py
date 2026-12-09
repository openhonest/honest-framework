# scenario: advance_cluster_stop removes the run only after the server stopped
# inherits: hd=python/honest-mutation/honest-mutation.hd::advance_cluster_stop -> feature=specs/features/honest-mutation.feature::advance_cluster_stop removes the run only after the server stopped
"""advance_cluster_stop removes the run only after the server stopped."""

import json, os, pathlib, shutil, stat, subprocess, sys, tempfile, time
import honest_mutation.run as unit

def check(bad, label, got, expect):
    if got != expect:
        bad.append(f"{label}: got {got!r}, expected {expect!r}")

JOB_PW, ADMIN_PW = "5e" * 16, "ad" * 16
UID = os.geteuid()


def derived_base():
    """The fixed owned child of a fresh parent that read_parent and run_base verified."""
    with tempfile.TemporaryDirectory() as tmp:
        parent = os.path.realpath(tmp)
        built = unit.run_base(parent, unit.read_parent(parent), UID)
    assert built == f"{parent}/honest-mutation-{UID}", built
    return built


BASE = derived_base()


def facts(**over):
    return {"identity": {"uid": UID, "pid": 42}, "base": BASE, "binaries": ["/b1", "/b2"], "run_token": "0a1b2c3d", "admin_password": ADMIN_PW, "started": "Mon Jan 1", **over}
TOKENS = {"name": "0123456789abcdef", "password": JOB_PW, "directory": "89abcdef"}
GOOD_BASE = {"is_directory": True, "owner": UID, "mode": 0o700}
SETUP = ["make_base", "read_base", "write_owner_record", "make_run_directories", "write_password_file", "run_initdb", "remove_password_file", "append_config", "start_server", "revoke_connect", "revoke_connect"]
def answer(ok=True, status=None, base=None):
    return {"succeeded": ok, "status": status, "base": base}
def drive(progress, f=None, fail=(), status=3, pgrep=1, base=GOOD_BASE):
    """Runs a cluster start. fail holds step names answered false. Returns (steps with phase, final progress)."""
    f, steps = f or facts(), []
    while progress["step"] is not None and len(steps) < 40:
        step = progress["step"]
        steps.append((step, progress["phase"]))
        if step == "read_base":
            a = answer(step not in fail, base=base)
        elif step == "read_server_status":
            a = answer(status is not None, status=status)
        elif step == "read_server_processes":
            a = answer(pgrep is not None, status=pgrep)
        else:
            a = answer(step not in fail)
        progress = unit.advance_cluster_start(progress, a, f)
    return steps, progress
def at(step, f=None):
    f = f or facts()
    progress = unit.begin_cluster_start(f)
    while progress["step"] != step:
        progress = unit.advance_cluster_start(progress, answer(base=GOOD_BASE), f)
    return progress
def names(steps):
    return [s for s, _ in steps]
def cluster():
    return unit.begin_cluster_start(facts())["cluster"]
def fx(progress, advance, fail=()):
    """Runs a fixture unit. fail holds statement or step names. Returns (asked, passwords carried for, final)."""
    asked, carried = [], []
    while progress["step"] is not None and len(asked) < 30:
        word = progress["statement"] if progress["step"] == "run_job_statement" else progress["step"]
        asked.append(word)
        if progress["password"] is not None:
            carried.append(word)
        progress = advance(progress, {"succeeded": word not in fail, "status": None, "base": None})
    return asked, carried, progress
SIX = ["make_job_directory", "create_role", "create_database", "revoke_connect", "grant_connect", "own_schema", "open_database"]
THREE = ["drop_database", "drop_role", "remove_job_directory"]


def probe_advance_cluster_stop_removes_the_run_only_after_the_server_st():
    bad = []
    for fail, expect in (((), ["stop_server", "remove_run"]), (("remove_run",), ["stop_server", "remove_run", "print_retained"]), (("stop_server",), ["stop_server", "print_retained"])):
        p, steps = unit.begin_cluster_stop(cluster()), []
        while p["step"] is not None and len(steps) < 8:
            steps.append((p["step"], p["phase"]))
            p = unit.advance_cluster_stop(p, answer(p["step"] not in fail))
        check(bad, str(fail), [names(steps), p["succeeded"]], [expect, not fail])
        check(bad, f"{fail} remove_run phase", [ph for s, ph in steps if s == "remove_run"], ["stopping"] * expect.count("remove_run"))
    return bad
