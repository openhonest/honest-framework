"""Shared by the probes of run removal."""

import os
import stat

import honest_mutation.run as unit


def campaign(tmp, token="0a1b2c3d", make=True):
    """A run as the harness makes it, under a verified parent in per-test scratch, through the public cards."""
    parent = os.path.realpath(tmp)
    base = unit.run_base(parent, unit.read_parent(parent), os.geteuid())
    unit.make_base(base)
    facts = unit.run_facts({"uid": os.geteuid(), "pid": os.getpid()}, base, ["/nowhere"], token, "ad" * 16, "now")
    cluster = unit.begin_cluster_start(facts)["cluster"]
    unit.write_owner_record(cluster, os.getpid(), "now")
    if make:
        unit.make_run_directories(cluster)
    return cluster


def snapshot(root):
    found = {}
    for folder, folders, files in os.walk(root):
        for name in folders + files:
            path = os.path.join(folder, name)
            info = os.lstat(path)
            content = open(path, "rb").read() if stat.S_ISREG(info.st_mode) else None
            found[os.path.relpath(path, root)] = (info.st_ino, stat.S_IFMT(info.st_mode), content)
    return found


def identity(path):
    info = os.lstat(path)
    return f"{info.st_dev}:{info.st_ino}"
