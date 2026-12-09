# scenario: run_located names the run folder a process may own
# inherits: hd=python/honest-mutation/honest-mutation.hd::run_located -> feature=specs/features/honest-mutation.feature::run_located names the run folder a process may own -> test=python/honest-mutation/conformance/probe_run_located_names_the_run_folder.py::probe_run_located_names_the_run_folder
"""run_located names the run folder a process may own."""

import honest_mutation.run as unit
from _support import canonical, check

DIRECTORY = "/a/honest-mutation-501/77-0a1b2c3d"
OWN = {"is_directory": True, "owner": 501, "mode": 0o700}
PARENT = {"resolved": "/a", "entry": OWN, "target": OWN, "target_identity": "1:2", "resolved_identity": "1:2", "ancestors": [{"is_directory": True, "owner": 0, "mode": 0o755}]}
ENTRY = {"present": True, "is_directory": True, "owner": 501, "identity": "1:9"}
RECORD = {"pid": 77, "directory": DIRECTORY, "identity": "1:9"}
SEEN = {"uid": 501, "pid": 77, "parent": PARENT, "base": OWN, "entry": ENTRY, "record_present": True, "record": RECORD, "job_entries": []}


def probe_run_located_names_the_run_folder():
    bad = canonical()
    check(bad, "own run folder", unit.run_located(DIRECTORY, SEEN), True)
    refused = {
        "unverified parent": {"parent": None}, "parent of another user": {"parent": {**PARENT, "target": {**OWN, "owner": 502}}},
        "base mode": {"base": {**OWN, "mode": 0o755}}, "base owner": {"base": {**OWN, "owner": 502}}, "base is not a directory": {"base": {**OWN, "is_directory": False}},
        "base unread": {"base": None}, "another process": {"pid": 78}, "another user": {"uid": 502},
    }
    for label, change in refused.items():
        check(bad, label, unit.run_located(DIRECTORY, {**SEEN, **change}), False)
    for path in ("/a/honest-mutation-501/78-0a1b2c3d", "/a/honest-mutation-501/77-0a1b2c3", "/a/honest-mutation-501/77-0A1B2C3D", "/a/honest-mutation-501/77-0a1b2c3d.owner",
                 "/a/honest-mutation-501/77-0a1b2c3d/s", "/a/77-0a1b2c3d", "/a/honest-mutation-502/77-0a1b2c3d", "/a/honest-mutation-501-x/77-0a1b2c3d", "/a//honest-mutation-501/77-0a1b2c3d"):
        check(bad, path, unit.run_located(path, SEEN), False)
    return bad
