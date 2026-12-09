# scenario: begin_fixture_prepare names a fixture inside the run from its tokens
# inherits: hd=python/honest-mutation/honest-mutation.hd::begin_fixture_prepare -> feature=specs/features/honest-mutation.feature::begin_fixture_prepare names a fixture inside the run from its tokens
"""begin_fixture_prepare names a fixture inside the run from its tokens."""

import json, os, pathlib, shutil, stat, subprocess, sys, tempfile, time
import urllib.parse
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


def probe_begin_fixture_prepare_names_a_fixture_inside_the_run_from_its():
    bad = []
    c = cluster()
    p = unit.begin_fixture_prepare(c, TOKENS)
    f = p["fixture"]
    check(bad, "step", p["step"], "make_job_directory")
    check(bad, "names", [f["role"], f["database"], f["directory"]], ["job_0123456789abcdef_role", "job_0123456789abcdef_db", c["directory"] + "/job-89abcdef"])
    check(bad, "target", f["target"] == f"postgresql://{f['role']}:{JOB_PW}@/{f['database']}?host={urllib.parse.quote(c['socket'], safe='')}&port=5432", True)
    check(bad, "no superuser password", ADMIN_PW in f["target"], False)
    second = unit.begin_fixture_prepare(c, {"name": "fedcba9876543210", "password": "6f" * 16, "directory": "76543210"})["fixture"]
    check(bad, "second names", [second["role"], second["database"], second["directory"]], ["job_fedcba9876543210_role", "job_fedcba9876543210_db", c["directory"] + "/job-76543210"])
    check(bad, "nothing shared", [second[key] != f[key] for key in ("role", "database", "directory")], [True, True, True])
    return bad
