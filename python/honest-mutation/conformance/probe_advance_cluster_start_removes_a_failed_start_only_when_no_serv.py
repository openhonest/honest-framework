# scenario: advance_cluster_start removes a failed start only when no server remains
# inherits: hd=python/honest-mutation/honest-mutation.hd::advance_cluster_start -> feature=specs/features/honest-mutation.feature::advance_cluster_start removes a failed start only when no server remains
"""advance_cluster_start removes a failed start only when no server remains."""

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


def probe_advance_cluster_start_removes_a_failed_start_only_when_no_serv():
    bad = []
    for failing, cause in (("revoke_connect", "stop_server"), ("revoke_connect", "remove_run"), ("start_server", "remove_run")):
        count = SETUP.index(failing) + 1
        for status, pgrep in ((3, 1), (3, 0), (3, None), (0, 1), (None, 1)):
            steps, p = drive(unit.begin_cluster_start(facts()), fail=(failing, cause), status=status, pgrep=pgrep)
            tail = names(steps)[count:]
            expect = ["stop_server"] + (["remove_run"] if cause == "remove_run" else []) + ["read_server_status"] + (["read_server_processes"] if status == 3 else [])
            if (status, pgrep) == (3, 1):
                expect += ["remove_run"] + (["print_retained"] if cause == "remove_run" else [])
                check(bad, f"{cause} final removal phase", [ph for s, ph in steps if s == "remove_run"][-1], "removing")
            else:
                expect += ["print_retained"]
            check(bad, f"{failing} {cause} status {status} pgrep {pgrep}", [tail, p["succeeded"]], [expect, False])
    return bad
