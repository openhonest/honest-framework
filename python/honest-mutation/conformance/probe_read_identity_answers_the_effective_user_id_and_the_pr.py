# scenario: read_identity answers the effective user id and the process id
# inherits: hd=python/honest-mutation/honest-mutation.hd::read_identity -> feature=specs/features/honest-mutation.feature::read_identity answers the effective user id and the process id
"""read_identity answers the effective user id and the process id."""

import json, os, pathlib, shutil, stat, subprocess, sys, tempfile, time
import honest_mutation.run as unit

def check(bad, label, got, expect):
    if got != expect:
        bad.append(f"{label}: got {got!r}, expected {expect!r}")


def probe_read_identity_answers_the_effective_user_id_and_the_pr():
    bad = []
    check(bad, "identity", unit.read_identity(), {"uid": os.geteuid(), "pid": os.getpid()})
    return bad
