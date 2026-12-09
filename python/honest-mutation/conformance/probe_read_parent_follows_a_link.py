# scenario: read_parent answers the identity of the run parent and of every folder above it
# inherits: hd=python/honest-mutation/honest-mutation.hd::read_parent -> feature=specs/features/honest-mutation.feature::read_parent answers the identity of the run parent and of every folder above it
"""read_parent answers the identity of the run parent and of every folder above it."""

import os
import pathlib
import tempfile

import honest_mutation.run as unit
from _support import canonical, check, missing


def probe_read_parent_follows_a_link():
    bad = canonical() + missing("read_parent", ["run_parent"])
    if bad:
        return bad
    uid = os.geteuid()
    with tempfile.TemporaryDirectory() as tmp:
        case = os.path.realpath(tmp)
        os.mkdir(f"{case}/d", 0o700)
        os.symlink(f"{case}/d", f"{case}/link")
        pathlib.Path(case, "file").touch()
        directory, link = unit.read_parent(f"{case}/d"), unit.read_parent(f"{case}/link")
        found = os.stat(f"{case}/d")
        mine = {"is_directory": True, "owner": uid, "mode": 0o700}
        check(bad, "directory", (directory["resolved"], directory["entry"], directory["target"]), (f"{case}/d", mine, mine))
        check(bad, "identities", (directory["target_identity"], directory["resolved_identity"]), (f"{found.st_dev}:{found.st_ino}",) * 2)
        check(bad, "folders above", len(directory["ancestors"]), len(pathlib.Path(case, "d").parents))
        check(bad, "link reaches the directory", (link["resolved"], link["target"], link["entry"]["is_directory"]), (f"{case}/d", mine, False))
        check(bad, "link is refused", unit.run_base(f"{case}/link", link, uid), None)
        check(bad, "directory is accepted", unit.run_base(f"{case}/d", directory, uid), f"{case}/d/honest-mutation-{uid}")
        check(bad, "file", unit.read_parent(f"{case}/file")["target"]["is_directory"], False)
        check(bad, "absent", unit.read_parent(f"{case}/none"), None)
    # Read only: the real system /tmp of this machine is accepted, under its own name.
    check(bad, "system /tmp", unit.run_base("/tmp", unit.read_parent("/tmp"), uid), f"/tmp/honest-mutation-{uid}")
    return bad
