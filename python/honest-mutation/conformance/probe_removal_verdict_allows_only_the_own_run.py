# scenario: removal_verdict allows a removal only for the campaign's own unchanged run
# inherits: hd=python/honest-mutation/honest-mutation.hd::removal_verdict -> feature=specs/features/honest-mutation.feature::removal_verdict allows a removal only for the campaign's own unchanged run
"""removal_verdict allows a removal only for the campaign's own unchanged run."""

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


def probe_removal_verdict_allows_only_the_own_run():
    bad = canonical()
    directory = "/a/honest-mutation-501/77-0a1b2c3d"
    cluster = {"directory": directory, "socket": directory + "/s", "binaries": "/b", "admin_password": "p", "connections_per_job": 5}
    own = {"is_directory": True, "owner": 501, "mode": 0o700}
    parent = {"resolved": "/a", "entry": own, "target": own, "target_identity": "1:2", "resolved_identity": "1:2", "ancestors": [{"is_directory": True, "owner": 0, "mode": 0o755}]}
    entry = {"present": True, "is_directory": True, "owner": 501, "identity": "1:9"}
    record = {"pid": 77, "directory": directory, "identity": "1:9"}
    seen = {"uid": 501, "pid": 77, "parent": parent, "base": own, "entry": entry, "record_present": True, "record": record, "job_entries": []}
    gone = {"present": False, "is_directory": False, "owner": None, "identity": None}
    at = lambda path: ({**cluster, "directory": path}, {**seen, "record": {**record, "directory": path}})
    check(bad, "own run", unit.removal_verdict(cluster, seen), "delete")
    check(bad, "only the record", unit.removal_verdict(cluster, {**seen, "entry": gone}), "record_only")
    check(bad, "nothing left", unit.removal_verdict(cluster, {**seen, "entry": gone, "record_present": False, "record": None}), "record_only")
    refused = {
        "unverified parent": {"parent": None}, "parent of another user": {"parent": {**parent, "target": {**own, "owner": 502}}},
        "base absent": {"base": None}, "base mode": {"base": {**own, "mode": 0o755}}, "base owner": {"base": {**own, "owner": 502}}, "base is a link": {"base": {**own, "is_directory": False}},
        "entry unreadable": {"entry": None}, "entry is a link": {"entry": {**entry, "is_directory": False}}, "entry owner": {"entry": {**entry, "owner": 502}},
        "entry replaced": {"entry": {**entry, "identity": "1:10"}}, "no recorded identity": {"record": {**record, "identity": None}},
        "record absent": {"record_present": False, "record": None}, "record unreadable": {"record": None}, "record unreadable, entry gone": {"record": None, "entry": gone},
        "record of another process": {"record": {**record, "pid": 78}}, "record of another directory": {"record": {**record, "directory": directory + "x"}},
        "another process": {"pid": 78}, "another user": {"uid": 502},
        "a job directory remains": {"job_entries": ["job-89abcdef"]}, "a job record remains": {"job_entries": ["job-89abcdef.owner"]}, "contents unlisted": {"job_entries": None},
    }
    for label, change in refused.items():
        check(bad, label, unit.removal_verdict(cluster, {**seen, **change}), "refuse")
    for path in ("/a/honest-mutation-501/77-0a1b2c3d/s", "/a/77-0a1b2c3d", "/a/honest-mutation-501-x/77-0a1b2c3d", "/a/honest-mutation-501/78-0a1b2c3d", "/a/honest-mutation-501/77-0a1b2c3",
                 "/a/honest-mutation-501/77-0a1b2c3d.owner", "/a/honest-mutation-501/..", "/a/honest-mutation-501/", "/a//honest-mutation-501/77-0a1b2c3d"):
        check(bad, path, unit.removal_verdict(*at(path)), "refuse")
    return bad
